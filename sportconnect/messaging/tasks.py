import logging

from celery import shared_task

from .services import purge_expired_messages

logger = logging.getLogger("sportconnect.messaging")


@shared_task
def purge_expired_messages_task():
    count = purge_expired_messages()
    logger.info("purged %s expired messages", count)
    return count
