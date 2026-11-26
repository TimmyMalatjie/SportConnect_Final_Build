"""Registry of moderation-enforceable content targets.

Reports are generic (ContentType + object id), so enforcement cannot assume a
single model. This module maps ``app_label.model_name`` to small adapters that
know how to apply and reverse moderation actions for that target.
"""

from django.contrib.contenttypes.models import ContentType
from django.utils import timezone

from .models import ModerationAction, Suspension


class UnsupportedTarget(Exception):
    """Raised when a target cannot safely enforce an action."""


def content_key(obj):
    return f"{obj._meta.app_label}.{obj._meta.model_name}"


def _ct_key(content_type):
    return f"{content_type.app_label}.{content_type.model}"


def _save(target, fields):
    target.save(update_fields=[*fields, "updated_at"])


def _prev(target, fields):
    return {field: getattr(target, field) for field in fields}


def _iso(value):
    return value.isoformat() if value is not None else None


def _from_iso(value):
    if value is None:
        return None
    from django.utils.dateparse import parse_datetime

    return parse_datetime(value)


def _visibility_private(target):
    visibility = getattr(target, "Visibility", None)
    if visibility is None or not hasattr(target, "visibility"):
        raise UnsupportedTarget("target has no visibility field")
    return visibility.PRIVATE


def _removed_status(target):
    status = getattr(target, "Status", None)
    if status is None or not hasattr(target, "status"):
        raise UnsupportedTarget("target has no status field")
    for name in ("REMOVED", "HIDDEN", "ARCHIVED"):
        if hasattr(status, name):
            return getattr(status, name)
    raise UnsupportedTarget("target status has no moderation state")


def _hide_content(target, payload):
    if hasattr(target, "visibility"):
        previous = _prev(target, ["visibility"])
        target.visibility = _visibility_private(target)
        _save(target, ["visibility"])
        payload.update({"effect": "visibility_private", "previous": previous})
        return payload
    if hasattr(target, "deleted_at") and hasattr(target, "soft_delete"):
        previous = {"deleted_at": _iso(target.deleted_at)}
        target.soft_delete()
        payload.update({"effect": "soft_delete", "previous": previous})
        return payload
    raise UnsupportedTarget("target has no hideable field")


def _remove_content(target, payload):
    # Prefer an explicit moderation state, then soft delete, then visibility.
    try:
        status_value = _removed_status(target)
    except UnsupportedTarget:
        status_value = None
    if status_value is not None:
        previous = _prev(target, ["status", "visibility"])
        target.status = status_value
        if hasattr(target, "visibility"):
            target.visibility = _visibility_private(target)
        _save(target, ["status", "visibility"])
        payload.update(
            {
                "effect": "status_removed",
                "previous": previous,
                "status": status_value,
            }
        )
        return payload
    if hasattr(target, "deleted_at") and hasattr(target, "soft_delete"):
        previous = {"deleted_at": _iso(target.deleted_at)}
        target.soft_delete()
        payload.update({"effect": "soft_delete", "previous": previous})
        return payload
    return _hide_content(target, payload)


def _reverse_content(target, payload):
    effect = payload.get("effect")
    previous = payload.get("previous") or {}
    if effect == "soft_delete":
        if hasattr(target, "deleted_at"):
            target.deleted_at = _from_iso(previous.get("deleted_at"))
            _save(target, ["deleted_at"])
        return
    if effect in {"visibility_private", "status_removed"}:
        changed = []
        if "visibility" in previous and hasattr(target, "visibility"):
            target.visibility = previous["visibility"]
            changed.append("visibility")
        if "status" in previous and hasattr(target, "status"):
            target.status = previous["status"]
            changed.append("status")
        if changed:
            _save(target, changed)
        return
    raise UnsupportedTarget("no reversible enforcement recorded")


def _warn_user(target, payload):
    payload.update({"effect": "warn", "target_user_id": target.pk})
    return payload


def _suspend_user(target, payload, moderator, permanent=False):
    if getattr(target, "is_staff", False):
        raise UnsupportedTarget("staff accounts cannot be suspended here")
    existing = target.suspensions.filter(is_active=True).first()
    if existing is not None:
        payload.update(
            {
                "effect": "suspend",
                "target_user_id": target.pk,
                "suspension_id": existing.pk,
                "already_active": True,
            }
        )
        return payload
    ends_at = None if permanent else timezone.now() + timezone.timedelta(days=7)
    suspension = Suspension.objects.create(
        user=target,
        reason=payload.get("reason", ""),
        starts_at=timezone.now(),
        ends_at=ends_at,
        issued_by=moderator,
    )
    payload.update(
        {
            "effect": "suspend" if not permanent else "ban",
            "target_user_id": target.pk,
            "suspension_id": suspension.pk,
        }
    )
    return payload


def _ban_user(target, payload, moderator):
    previous = {"is_active": target.is_active, "is_locked": target.is_locked}
    _suspend_user(target, payload, moderator, permanent=True)
    target.is_active = False
    target.is_locked = True
    target.save(update_fields=["is_active", "is_locked"])
    payload["previous"] = previous
    payload["effect"] = "ban"
    return payload


def _reverse_user(target, payload):
    effect = payload.get("effect")
    if effect in {"suspend", "ban"}:
        suspension_id = payload.get("suspension_id")
        if suspension_id and not payload.get("already_active"):
            suspension = Suspension.objects.filter(pk=suspension_id).first()
            if suspension is not None and suspension.is_active:
                suspension.is_active = False
                suspension.lifted_at = timezone.now()
                suspension.save(
                    update_fields=["is_active", "lifted_at", "updated_at"]
                )
        if effect == "ban":
            previous = payload.get("previous") or {}
            target.is_active = previous.get("is_active", True)
            target.is_locked = previous.get("is_locked", False)
            target.save(update_fields=["is_active", "is_locked"])
        return
    if effect == "warn":
        return
    raise UnsupportedTarget("no reversible enforcement recorded")


def _content_or_user_target(target, action):
    if action in {
        ModerationAction.Action.WARN,
        ModerationAction.Action.SUSPEND,
        ModerationAction.Action.BAN,
    }:
        return target if content_key(target) == "accounts.user" else None
    if action in {
        ModerationAction.Action.REMOVE_CONTENT,
        ModerationAction.Action.HIDE_CONTENT,
    }:
        return None if content_key(target) == "accounts.user" else target
    return None


def apply_target_action(target, action, reason, moderator):
    """Apply ``action`` to ``target`` and return an audit payload."""
    payload = {"action": action, "reason": reason, "target_key": content_key(target)}
    if action == ModerationAction.Action.DISMISS:
        payload["effect"] = "dismiss"
        return payload

    if action in {
        ModerationAction.Action.WARN,
        ModerationAction.Action.SUSPEND,
        ModerationAction.Action.BAN,
    }:
        user_target = _content_or_user_target(target, action)
        if user_target is None:
            raise UnsupportedTarget("user action requires a user target")
        if action == ModerationAction.Action.WARN:
            return _warn_user(user_target, payload)
        if action == ModerationAction.Action.SUSPEND:
            return _suspend_user(user_target, payload, moderator)
        return _ban_user(user_target, payload, moderator)

    content_target = _content_or_user_target(target, action)
    if content_target is None:
        raise UnsupportedTarget("content action requires a content target")
    if action == ModerationAction.Action.HIDE_CONTENT:
        return _hide_content(content_target, payload)
    if action == ModerationAction.Action.REMOVE_CONTENT:
        return _remove_content(content_target, payload)
    raise UnsupportedTarget(f"unsupported action {action}")


def reverse_target_action(target, payload):
    effect = payload.get("effect")
    if effect in {"visibility_private", "status_removed", "soft_delete"}:
        return _reverse_content(target, payload)
    if effect in {"warn", "suspend", "ban"}:
        return _reverse_user(target, payload)
    if effect == "dismiss":
        return
    raise UnsupportedTarget("unsupported reversal")


def resolve_report_target(report):
    return report.target


def target_for_action(case, action, content_object=None):
    """Choose the enforcement target for a case action.

    User actions always target ``case.subject_user``. Content actions target the
    explicit object when supplied, otherwise the first report's target.
    """
    if action in {
        ModerationAction.Action.WARN,
        ModerationAction.Action.SUSPEND,
        ModerationAction.Action.BAN,
    }:
        if content_object is not None and content_key(content_object) == "accounts.user":
            return content_object
        return case.subject_user
    if content_object is not None:
        return content_object
    for report in case.reports.select_related("content_type"):
        target = report.target
        if target is not None:
            return target
    return case.subject_user
