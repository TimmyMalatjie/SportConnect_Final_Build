import logging

from celery import shared_task
from django.db.models import F

from .models import JobAlert, JobApplication, JobListing
from .services import expire_job_listings

logger = logging.getLogger("sportconnect.jobs")


@shared_task
def expire_job_listings_task():
    return expire_job_listings()


def notify_job_alerts_for_listing(listing):
    alerts = JobAlert.objects.filter(is_active=True).select_related("user", "city")
    notified = 0
    for alert in alerts:
        if alert.listing_type and alert.listing_type != listing.listing_type:
            continue
        if alert.city_id and alert.city_id != listing.city_id:
            continue
        if alert.work_arrangement and alert.work_arrangement != listing.work_arrangement:
            continue
        if alert.experience_level and alert.experience_level != listing.experience_level:
            continue
        if alert.keywords:
            keywords = alert.keywords.lower()
            haystack = f"{listing.title} {listing.description}".lower()
            if keywords not in haystack:
                continue
        from notifications.services import send_notification

        channels = ["in_app"]
        if alert.email_enabled:
            channels.append("email")
        if alert.push_enabled:
            channels.append("push")
        send_notification(
            alert.user,
            "system",
            f"New job matching your alert: {listing.title}",
            url=listing.get_absolute_url(),
            content_object=listing,
            channels=channels,
        )
        notified += 1
    logger.info("job alert notifications sent: %s for listing %s", notified, listing.pk)
    return notified
