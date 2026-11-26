from django.db import models

from core.models import TimeStampedModel


class ImportedActivity(TimeStampedModel):
    connection = models.ForeignKey(
        "WearableConnection",
        on_delete=models.CASCADE,
        related_name="imported_activities",
    )
    external_id = models.CharField(max_length=255)
    name = models.CharField(max_length=200, blank=True)
    activity_type = models.CharField(max_length=50)
    started_at = models.DateTimeField()
    duration_seconds = models.PositiveIntegerField(null=True, blank=True)
    distance_m = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True
    )
    calories = models.PositiveIntegerField(null=True, blank=True)
    average_heart_rate = models.PositiveSmallIntegerField(null=True, blank=True)
    max_heart_rate = models.PositiveSmallIntegerField(null=True, blank=True)
    heart_rate_zones = models.JSONField(default=dict, blank=True)
    gps_route = models.JSONField(default=dict, blank=True)

    class Meta:
        verbose_name_plural = "Imported Activities"
        ordering = ["-started_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["connection", "external_id"],
                name="uniq_importedact_conn_ext",
            )
        ]

    def __str__(self):
        return f"{self.activity_type} {self.name} at {self.started_at:%Y-%m-%d}"
