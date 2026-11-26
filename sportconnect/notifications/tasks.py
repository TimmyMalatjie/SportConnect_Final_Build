import logging

from celery import shared_task

from .services import deliver_pending_deliveries, send_notification_digests

logger = logging.getLogger("sportconnect.notifications")


@shared_task
def deliver_notifications_task(limit=200):
    return deliver_pending_deliveries(limit=limit)


@shared_task
def send_notification_digests_task():
    return send_notification_digests()
