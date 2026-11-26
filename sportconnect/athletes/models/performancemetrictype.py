from django.db import models

from core.models import TimeStampedModel


class PerformanceMetricType(TimeStampedModel):
    name = models.CharField(max_length=100, unique=True)
    unit = models.CharField(max_length=20)
    category = models.CharField(max_length=50, blank=True)
    sport = models.ForeignKey(
        "taxonomy.Sport",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="performance_metric_types",
    )
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.unit})"
