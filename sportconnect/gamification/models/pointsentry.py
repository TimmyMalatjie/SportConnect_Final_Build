from django.conf import settings
from django.db import models
from django.contrib.contenttypes.models import ContentType
from core.models import TimeStampedModel


class PointsEntry(TimeStampedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="points_entries"
    )
    points = models.IntegerField()
    reason = models.CharField(max_length=200)
    source_content_type = models.ForeignKey(
        "contenttypes.ContentType", on_delete=models.SET_NULL, null=True, blank=True
    )
    source_object_id = models.PositiveBigIntegerField(null=True, blank=True)

    class Meta:
        verbose_name_plural = "Points Entries"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user}: {self.points:+d} ({self.reason})"


