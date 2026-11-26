import logging

from celery import shared_task

from .services import run_saved_search_alerts

logger = logging.getLogger("sportconnect.discovery")


@shared_task
def send_saved_search_alerts_task():
    sent = run_saved_search_alerts()
    logger.info("sent %s saved-search alerts", sent)
    return sent
