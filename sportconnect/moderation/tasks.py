import logging

from celery import shared_task
from django.utils import timezone

from moderation.models import Suspension

logger = logging.getLogger("sportconnect.moderation")


@shared_task
def deactivate_expired_suspensions_task():
    now = timezone.now()
    count = Suspension.objects.filter(
        is_active=True, ends_at__isnull=False, ends_at__lte=now
    ).update(is_active=False, lifted_at=now)
    logger.info("deactivated %s expired suspensions", count)
    return count
