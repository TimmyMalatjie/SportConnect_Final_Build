import logging

from celery import shared_task

from .services import cleanup_privacy_data

logger = logging.getLogger("sportconnect.privacy")


@shared_task
def cleanup_privacy_data_task(audit_days=365):
    return cleanup_privacy_data(audit_days=audit_days)
