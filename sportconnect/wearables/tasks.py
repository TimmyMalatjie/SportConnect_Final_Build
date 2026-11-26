import logging

from celery import shared_task

from .services import process_webhook_events, run_sync_for_all

logger = logging.getLogger("sportconnect.wearables")


@shared_task
def run_wearable_sync_task():
    runs = run_sync_for_all()
    logger.info("ran %s wearable sync run(s)", len(runs))
    return len(runs)


@shared_task
def process_webhook_events_task(limit=50):
    processed = process_webhook_events(limit=limit)
    logger.info("processed %s wearable webhook events", processed)
    return processed
