import uuid

from django.db import models

from core.models import TimeStampedModel, VisibilityModel


class HealthRecordModel(TimeStampedModel, VisibilityModel):
    """Base for restricted health records: public UUID and private visibility."""

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    visibility = models.CharField(
        max_length=15,
        choices=VisibilityModel.Visibility,
        default=VisibilityModel.Visibility.PRIVATE,
    )

    class Meta:
        abstract = True
