import logging

from celery import shared_task

from .services import cleanup_stale_media, process_pending_media_jobs

logger = logging.getLogger("sportconnect.media")


@shared_task
def process_media_jobs_task(limit=100):
    jobs = process_pending_media_jobs(limit=limit)
    logger.info("processed %s media jobs", len(jobs))
    return len(jobs)


@shared_task
def cleanup_stale_media_task(hours=24, days=30, dry_run=False):
    result = cleanup_stale_media(hours=hours, days=days, dry_run=dry_run)
    logger.info("media cleanup: %s", result)
    return result
