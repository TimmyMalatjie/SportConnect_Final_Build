from django.conf import settings
from django.db import models

from core.models import TimeStampedModel


class DataDeletionRequest(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PROCESSING = "processing", "Processing"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="data_deletion_requests",
    )
    status = models.CharField(max_length=15, choices=Status, default=Status.PENDING)
    reason = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"DataDeletionRequest for {self.user} ({self.status})"
