import logging
from datetime import timedelta

from celery import shared_task
from django.apps import apps
from django.conf import settings
from django.utils import timezone

from core.models import SoftDeleteModel

logger = logging.getLogger("sportconnect.core")


@shared_task
def purge_soft_deleted_task(days=None):
    retention = days if days is not None else settings.SOFT_DELETE_RETENTION_DAYS
    cutoff = timezone.now() - timedelta(days=retention)
    purged = 0
    for model in apps.get_models():
        if not (issubclass(model, SoftDeleteModel) and model is not SoftDeleteModel):
            continue
        deleted = model.all_objects.filter(deleted_at__lte=cutoff)
        count, _ = deleted.delete()
        purged += count
    logger.info("purged %s soft-deleted rows", purged)
    return purged
