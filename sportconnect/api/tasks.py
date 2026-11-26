import logging

from celery import shared_task

from .services import cleanup_api_data

logger = logging.getLogger("sportconnect.api")


@shared_task
def cleanup_api_data_task(days=90):
    return cleanup_api_data(days=days)
