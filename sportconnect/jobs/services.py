from django.db import models, transaction
from django.utils import timezone

from notifications.services import send_notification

from .exceptions import JobStateError
from .models import JobAlert, JobApplication, JobListing

S = JobApplication.Status

# Statuses an employer (listing poster / staff) may move an application to.
_EMPLOYER_TRANSITIONS = {
    S.SUBMITTED: {S.IN_REVIEW, S.REJECTED},
    S.IN_REVIEW: {S.INTERVIEW, S.OFFERED, S.REJECTED},
    S.INTERVIEW: {S.OFFERED, S.REJECTED, S.IN_REVIEW},
    S.OFFERED: {S.HIRED, S.REJECTED},
    S.HIRED: set(),
    S.REJECTED: set(),
    S.WITHDRAWN: set(),
}

# Statuses from which the applicant may withdraw their application.
_WITHDRAWABLE = {S.SUBMITTED, S.IN_REVIEW, S.INTERVIEW, S.OFFERED}


@transaction.atomic
def submit_application(applicant, listing, cover_letter="", resume_asset=None, resume_file=None):
    if resume_asset is None and resume_file is not None:
        from media.services import create_media_asset

        resume_asset = create_media_asset(
            applicant,
            resume_file,
            alt_text=getattr(resume_file, "name", "Resume"),
            kind="document",
        )
    application = JobApplication.objects.create(
        listing=listing,
        applicant=applicant,
        cover_letter=cover_letter,
        resume_asset=resume_asset,
    )
    JobListing.objects.filter(pk=listing.pk).update(
        application_count=models.F("application_count") + 1
    )
    listing.refresh_from_db(fields=["application_count"])
    send_notification(
        listing.poster,
        "system",
        f"New application for {listing.title}",
        actor=applicant,
        url=listing.get_absolute_url(),
        content_object=listing,
    )
    return application


def advance_application_status(application, new_status, actor=None, note=""):
    """Employer-driven status change; enforces the application state machine."""
    old_status = application.status
    if old_status == new_status:
        return application
    if new_status == S.WITHDRAWN:
        raise JobStateError(
            "Applicants withdraw their own applications; employers cannot set withdrawn."
        )
    allowed = _EMPLOYER_TRANSITIONS.get(old_status, set())
    if new_status not in allowed:
        raise JobStateError(
            f"Cannot move an application from '{old_status}' to '{new_status}'."
        )
    application.status = new_status
    if actor is not None:
        application.reviewed_by = actor
    application.save()
    application.status_events.create(
        from_status=old_status,
        to_status=new_status,
        changed_by=actor,
        note=note,
    )
    if new_status == S.HIRED:
        _on_application_hired(application, actor)
    send_notification(
        application.applicant,
        "system",
        f"Your application for {application.listing.title} is now {application.get_status_display().lower()}",
        actor=actor,
        content_object=application,
    )
    return application


def withdraw_application(application, actor=None):
    """Applicant withdraws their own application."""
    if application.status not in _WITHDRAWABLE:
        raise JobStateError(
            "This application can no longer be withdrawn."
        )
    old_status = application.status
    application.status = S.WITHDRAWN
    application.save(update_fields=["status", "updated_at"])
    application.status_events.create(
        from_status=old_status,
        to_status=S.WITHDRAWN,
        changed_by=actor,
        note="Withdrawn by applicant",
    )
    JobListing.objects.filter(pk=application.listing_id).update(
        application_count=models.F("application_count") - 1
    )
    send_notification(
        application.listing.poster,
        "system",
        f"{application.applicant.username} withdrew their application for {application.listing.title}",
        actor=actor or application.applicant,
        content_object=application,
    )
    return application


def _on_application_hired(application, actor=None):
    """Side effects of a hire: org membership + notifications."""
    listing = application.listing
    employer = listing.employer
    if employer is not None:
        from organizations.models import OrganizationMembership

        OrganizationMembership.objects.update_or_create(
            organization=employer,
            user=application.applicant,
            defaults={
                "status": OrganizationMembership.Status.ACTIVE,
                "role": OrganizationMembership.Role.MEMBER,
                "joined_on": timezone.localdate(),
            },
        )
        for admin in employer.memberships.filter(
            status=OrganizationMembership.Status.ACTIVE,
            role=OrganizationMembership.Role.ADMIN,
        ).exclude(user=application.applicant).select_related("user")[:20]:
            send_notification(
                admin.user,
                "system",
                f"{application.applicant.username} was hired for {listing.title}",
                actor=actor or application.applicant,
                content_object=application,
            )


def expire_job_listings():
    """Mark active listings past their closing date as expired."""
    today = timezone.localdate()
    return JobListing.objects.filter(
        status=JobListing.Status.ACTIVE, closes_on__lt=today
    ).update(status=JobListing.Status.EXPIRED)


def create_job_alert(user, keywords="", city=None, listing_type="", is_active=True):
    return JobAlert.objects.create(
        user=user,
        keywords=keywords,
        city=city,
        listing_type=listing_type or "",
        is_active=is_active,
    )
