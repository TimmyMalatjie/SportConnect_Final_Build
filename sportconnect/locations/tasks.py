import logging

from celery import shared_task

from .services import send_safety_advisories

logger = logging.getLogger("sportconnect.locations")


@shared_task
def send_safety_advisories_task(within_hours=24):
    sent = send_safety_advisories(within_hours=within_hours)
    logger.info("sent %s safety advisories", sent)
    return sent


@shared_task
def sync_weather_snapshots_task(max_age_minutes=30):
    from .services import sync_weather_snapshots

    created = sync_weather_snapshots(max_age_minutes=max_age_minutes)
    logger.info("synced %s weather snapshots", created)
    return created
