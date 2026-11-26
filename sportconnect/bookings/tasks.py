import logging

from celery import shared_task

from .services import send_booking_reminders

logger = logging.getLogger("sportconnect.bookings")


@shared_task
def send_booking_reminders_task():
    sent = send_booking_reminders()
    logger.info("sent %s booking reminders", sent)
    return sent
