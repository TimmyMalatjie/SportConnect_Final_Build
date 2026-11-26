from django.utils import timezone

from notifications.services import send_notification
from teams.models import TeamMembership

from .exceptions import RecruitmentStateError
from .models import RecruitmentApplication

S = RecruitmentApplication.Status

# Reviewer-driven transitions; WITHDRAWN is applicant-only.
_REVIEW_TRANSITIONS = {
    S.SUBMITTED: {S.IN_REVIEW, S.TRIAL_INVITED, S.ACCEPTED, S.REJECTED},
    S.IN_REVIEW: {S.TRIAL_INVITED, S.ACCEPTED, S.REJECTED},
    S.TRIAL_INVITED: {S.IN_REVIEW, S.ACCEPTED, S.REJECTED},
    S.ACCEPTED: {S.REJECTED},
    S.REJECTED: set(),
    S.WITHDRAWN: set(),
}

# Statuses from which the applicant may withdraw.
_WITHDRAWABLE = {S.SUBMITTED, S.IN_REVIEW, S.TRIAL_INVITED, S.ACCEPTED}


def submit_application(applicant, post, message="", position=""):
    application = RecruitmentApplication.objects.create(
        post=post, applicant=applicant, message=message, position=position
    )
    send_notification(
        post.posted_by,
        "system",
        f"New application for {post.title}",
        actor=applicant,
        content_object=post,
    )
    return application


def review_application(application, new_status, reviewer):
    old_status = application.status
    if old_status == new_status:
        return application
    if new_status == S.WITHDRAWN:
        raise RecruitmentStateError(
            "Applicants withdraw their own applications; reviewers cannot set withdrawn."
        )
    if new_status not in _REVIEW_TRANSITIONS.get(old_status, set()):
        raise RecruitmentStateError(
            f"Cannot move an application from '{old_status}' to '{new_status}'."
        )
    application.status = new_status
    application.reviewed_by = reviewer
    application.reviewed_at = timezone.now()
    application.save()
    send_notification(
        application.applicant,
        "system",
        f"Your application for {application.post.title} is now {application.get_status_display().lower()}",
        actor=reviewer,
        content_object=application,
    )
    if new_status == S.ACCEPTED:
        _create_team_membership(application)
    elif old_status == S.ACCEPTED:
        _revoke_team_membership(application, TeamMembership.Status.REMOVED)
    return application


def withdraw_application(application, actor=None):
    """Applicant withdraws their own application."""
    if application.status not in _WITHDRAWABLE:
        raise RecruitmentStateError("This application can no longer be withdrawn.")
    old_status = application.status
    application.status = S.WITHDRAWN
    application.reviewed_at = timezone.now()
    application.save(update_fields=["status", "reviewed_at", "updated_at"])
    if old_status == S.ACCEPTED:
        _revoke_team_membership(application, TeamMembership.Status.LEFT)
    send_notification(
        application.post.posted_by,
        "system",
        f"{application.applicant.username} withdrew their application for {application.post.title}",
        actor=actor or application.applicant,
        content_object=application,
    )
    return application


def _create_team_membership(application):
    """Section 10: roster places are created here, never elsewhere."""
    from teams.services import add_member

    return add_member(
        application.post.team,
        application.applicant,
        role=TeamMembership.Role.PLAYER,
    )


def _revoke_team_membership(application, status):
    """Remove the roster place granted by a previously accepted application."""
    from teams.services import revoke_membership

    membership = TeamMembership.objects.filter(
        team=application.post.team,
        user=application.applicant,
        status=TeamMembership.Status.ACTIVE,
    ).first()
    if membership is None:
        return None
    return revoke_membership(membership, status)
