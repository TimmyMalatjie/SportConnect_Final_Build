import logging

from celery import shared_task

from .services import (
    expire_subscriptions, generate_weekly_payouts, process_webhook_event,
)

logger = logging.getLogger("sportconnect.payments")


@shared_task
def generate_payouts_task():
    payouts = generate_weekly_payouts()
    logger.info("generated %s payouts", len(payouts))
    return len(payouts)


@shared_task
def expire_subscriptions_task():
    count = expire_subscriptions()
    logger.info("expired %s subscriptions", count)
    return count


@shared_task
def process_payment_webhook_task(event_id):
    from .models import PaymentWebhookEvent

    try:
        event = PaymentWebhookEvent.objects.get(pk=event_id)
    except PaymentWebhookEvent.DoesNotExist:
        logger.warning("payment webhook event %s not found", event_id)
        return None
    return process_webhook_event(event)
