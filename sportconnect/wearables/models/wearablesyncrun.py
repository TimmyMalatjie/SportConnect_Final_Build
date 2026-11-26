from django.db import models
from django.utils import timezone

from core.models import TimeStampedModel


class WearableSyncRun(TimeStampedModel):
    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        RUNNING = "running", "Running"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"

    connection = models.ForeignKey(
        "WearableConnection",
        on_delete=models.CASCADE,
        related_name="sync_runs",
    )
    status = models.CharField(
        max_length=10, choices=Status, default=Status.QUEUED
    )
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    activities_imported = models.PositiveIntegerField(default=0)
    error_message = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"SyncRun {self.pk} for {self.connection} ({self.status})"

    def start(self):
        self.status = self.Status.RUNNING
        self.started_at = timezone.now()
        self.save(update_fields=["status", "started_at", "updated_at"])

    def succeed(self, activities_imported=0):
        self.status = self.Status.SUCCEEDED
        self.finished_at = timezone.now()
        self.activities_imported = activities_imported
        self.save(
            update_fields=[
                "status", "finished_at", "activities_imported", "updated_at"
            ]
        )

    def fail(self, error_message=""):
        self.status = self.Status.FAILED
        self.finished_at = timezone.now()
        self.error_message = error_message
        self.save(
            update_fields=["status", "finished_at", "error_message", "updated_at"]
        )
