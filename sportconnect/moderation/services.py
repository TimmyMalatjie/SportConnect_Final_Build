import logging

from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.utils import timezone

from .models import ModerationAction, ModerationCase, Report, Suspension

logger = logging.getLogger("sportconnect.moderation")

# Reasons that trigger immediate escalation to priority-1 when a user
# accumulates this many open reports against them.
_ESCALATION_THRESHOLD = 3
_HIGH_PRIORITY_REASONS = {
    Report.Reason.BULLYING,
    Report.Reason.BODY_SHAMING,
    Report.Reason.HATE_SPEECH,
    Report.Reason.PED_PROMOTION,
}


def submit_report(reporter, content_object, reason, details=""):
    """
    User-facing entry point for reporting content.
    Creates the Report row and auto-escalates to a priority-1 case when
    the subject has >= _ESCALATION_THRESHOLD open reports for a high-priority reason.
    """
    from django.contrib.contenttypes.models import ContentType

    ct = ContentType.objects.get_for_model(content_object)
    report = Report.objects.create(
        reporter=reporter,
        content_type=ct,
        object_id=content_object.pk,
        reason=reason,
        details=details,
    )

    # Auto-escalate high-priority reasons that breach the threshold
    if reason in _HIGH_PRIORITY_REASONS:
        open_count = Report.objects.filter(
            content_type=ct,
            object_id=content_object.pk,
            status=Report.Status.OPEN,
            reason=reason,
        ).count()
        if open_count >= _ESCALATION_THRESHOLD:
            unassigned = Report.objects.filter(
                content_type=ct,
                object_id=content_object.pk,
                status=Report.Status.OPEN,
                moderation_case__isnull=True,
            )
            if unassigned.exists():
                open_case(
                    list(unassigned),
                    summary=f"Auto-escalated: {open_count} × {reason} reports",
                    priority=1,
                )
    return report


def check_content_filter(text, scope=""):
    """
    Run text against active ContentFilterRule rows.
    Returns a list of matching rules (empty = clean).
    """
    from .models import ContentFilterRule
    import re

    rules = ContentFilterRule.objects.filter(is_active=True)
    if scope:
        rules = rules.filter(scope__in=[scope, ""])
    matches = []
    for rule in rules:
        try:
            if re.search(rule.pattern, text, re.IGNORECASE):
                matches.append(rule)
        except re.error:
            if rule.pattern.lower() in text.lower():
                matches.append(rule)
    return matches


_AI_ACTIONS = {"allow", "flag", "auto_hide", "block"}


def ai_screen_text(text, scope=""):
    """Optional external AI classifier. Returns a result dict or None.

    Fail-open by design: any error, timeout, or malformed response returns
    None so moderation never depends on the external service being up.
    """
    endpoint = getattr(settings, "MODERATION_AI_ENDPOINT", "")
    if not endpoint or not (text or "").strip():
        return None
    import requests

    headers = {"Content-Type": "application/json"}
    api_key = getattr(settings, "MODERATION_AI_API_KEY", "")
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    try:
        response = requests.post(
            endpoint,
            json={"text": text, "scope": scope},
            headers=headers,
            timeout=getattr(settings, "MODERATION_AI_TIMEOUT", 5),
        )
        response.raise_for_status()
        data = response.json()
    except Exception:
        logger.warning("AI moderation screen failed", exc_info=True)
        return None
    action = data.get("action")
    if action not in _AI_ACTIONS:
        logger.warning("AI moderation returned invalid action %r", action)
        return None
    logger.info(
        "AI moderation screen scope=%s action=%s confidence=%s categories=%s",
        scope, action, data.get("confidence"), data.get("categories"),
    )
    return data


def auto_moderate_text(text, scope=""):
    """Apply active content-filter rules and return policy action."""
    matches = check_content_filter(text, scope=scope)
    actions = {rule.action for rule in matches}
    if "block" in actions:
        return "block", matches
    if "auto_hide" in actions:
        return "auto_hide", matches
    if matches:
        return "flag", matches
    ai = ai_screen_text(text, scope=scope)
    if ai and ai["action"] != "allow":
        return ai["action"], matches
    return "allow", []


def _infer_subject_user(reports):
    """Best-effort owner of the reported content, used for case subject_user."""
    for report in reports:
        target = report.target
        if target is None:
            continue
        owner = (
            getattr(target, "author", None)
            or getattr(target, "user", None)
            or getattr(target, "owner", None)
            or getattr(target, "created_by", None)
        )
        if owner is None and hasattr(target, "profile"):
            owner = getattr(target.profile, "user", None)
        if owner is not None:
            return owner
    return None


def _notify(user, title, body="", url="", content_object=None):
    if user is None:
        return
    from notifications.services import send_notification

    send_notification(
        user,
        "moderation",
        title,
        body=body,
        url=url,
        content_object=content_object,
    )


def open_case(reports, summary="", priority=2, assigned_to=None):
    reports = list(reports)
    case = ModerationCase.objects.create(
        subject_user=_infer_subject_user(reports),
        assigned_to=assigned_to,
        summary=summary,
        priority=priority,
    )
    for report in reports:
        report.moderation_case = case
        report.status = Report.Status.UNDER_REVIEW
        report.save(update_fields=["moderation_case", "status", "updated_at"])
    return case


def _enforcement_target(case, action, content_object):
    from .registry import target_for_action

    return target_for_action(case, action, content_object=content_object)


def _apply_enforcement(action_obj, target, reason, moderator):
    from .registry import UnsupportedTarget, apply_target_action

    if target is None:
        action_obj.enforcement_result = {
            "applied": False,
            "error": "no enforceable target",
        }
        return action_obj
    action_obj.content_type = ContentType.objects.get_for_model(target)
    action_obj.object_id = target.pk
    try:
        payload = apply_target_action(
            target, action_obj.action, reason, moderator
        )
    except UnsupportedTarget as exc:
        payload = {
            "applied": False,
            "error": str(exc),
            "target_key": f"{target._meta.app_label}.{target._meta.model_name}",
        }
    except Exception as exc:  # pragma: no cover - defensive audit trail
        payload = {
            "applied": False,
            "error": f"enforcement failed: {exc}",
            "target_key": f"{target._meta.app_label}.{target._meta.model_name}",
        }
    else:
        payload["applied"] = True
    action_obj.enforcement_result = payload
    return action_obj


def apply_action(case, moderator, action, reason, content_object=None):
    action_obj = ModerationAction.objects.create(
        case=case,
        moderator=moderator,
        action=action,
        reason=reason,
    )
    target = _enforcement_target(case, action, content_object)
    _apply_enforcement(action_obj, target, reason, moderator)
    action_obj.save(
        update_fields=[
            "content_type",
            "object_id",
            "enforcement_result",
            "updated_at",
        ]
    )
    case.status = ModerationCase.Status.IN_REVIEW
    case.save(update_fields=["status", "updated_at"])
    _notify(
        case.subject_user,
        f"Moderation action: {action_obj.get_action_display()}",
        body=f"Reason: {reason}. You can appeal this decision.",
        url=f"/moderation/cases/{case.pk}/appeal/",
        content_object=case,
    )
    return action_obj


def reverse_case_enforcement(case, moderator=None):
    """Reverse recorded enforcement for a case after an overturned appeal."""
    from .registry import UnsupportedTarget, reverse_target_action

    reversed_count = 0
    actions = case.actions.filter(reversed_at__isnull=True).order_by(
        "-created_at"
    )
    for action_obj in actions:
        result = action_obj.enforcement_result or {}
        if not result.get("applied"):
            action_obj.reversed_at = timezone.now()
            action_obj.save(update_fields=["reversed_at", "updated_at"])
            continue
        target = action_obj.target
        if target is None:
            action_obj.reversed_at = timezone.now()
            action_obj.save(update_fields=["reversed_at", "updated_at"])
            continue
        try:
            reverse_target_action(target, result)
        except UnsupportedTarget as exc:
            result["reversal_error"] = str(exc)
            action_obj.enforcement_result = result
            action_obj.save(
                update_fields=["enforcement_result", "updated_at"]
            )
            continue
        result["reversed"] = True
        result["reversed_by_id"] = getattr(moderator, "pk", None)
        action_obj.enforcement_result = result
        action_obj.reversed_at = timezone.now()
        action_obj.save(
            update_fields=["enforcement_result", "reversed_at", "updated_at"]
        )
        reversed_count += 1
    if reversed_count:
        _notify(
            case.subject_user,
            "Moderation decision overturned",
            body="The enforcement action on your case has been reversed.",
            url="/moderation/appeals/",
            content_object=case,
        )
    return reversed_count


def resolve_case(case, moderator, action, reason, content_object=None):
    action_obj = apply_action(case, moderator, action, reason, content_object)
    case.status = ModerationCase.Status.ACTIONED
    case.resolved_at = timezone.now()
    case.save(update_fields=["status", "resolved_at", "updated_at"])
    for report in case.reports.all():
        report.status = Report.Status.RESOLVED
        report.save(update_fields=["status", "updated_at"])
    _notify(
        case.subject_user,
        "Moderation case resolved",
        body=f"Action: {action_obj.get_action_display()}. Reason: {reason}.",
        url="/moderation/appeals/",
        content_object=case,
    )
    for report in case.reports.all():
        _notify(
            report.reporter,
            "Your report was reviewed",
            body=f"Case outcome: {action_obj.get_action_display()}.",
            url="/moderation/reports/",
            content_object=report,
        )
    return action_obj


def dismiss_case(case):
    case.status = ModerationCase.Status.DISMISSED
    case.resolved_at = timezone.now()
    case.save(update_fields=["status", "resolved_at", "updated_at"])
    for report in case.reports.all():
        report.status = Report.Status.DISMISSED
        report.save(update_fields=["status", "updated_at"])
        _notify(
            report.reporter,
            "Your report was reviewed",
            body="No action was taken; the case was dismissed.",
            url="/moderation/reports/",
            content_object=report,
        )
    return case


def suspend_user(user, reason, issued_by, ends_at=None):
    suspension = Suspension.objects.create(
        user=user,
        reason=reason,
        starts_at=timezone.now(),
        ends_at=ends_at,
        issued_by=issued_by,
    )
    _notify(
        user,
        "Your account has been suspended",
        body=f"Reason: {reason}. You can submit an appeal from your appeals page.",
        url="/moderation/appeals/",
        content_object=suspension,
    )
    return suspension


def lift_suspension(suspension, by=None):
    suspension.is_active = False
    suspension.lifted_at = timezone.now()
    suspension.save(update_fields=["is_active", "lifted_at", "updated_at"])
    return suspension
