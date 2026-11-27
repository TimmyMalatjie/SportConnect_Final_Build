from django.db import models

from core.constants import UNIT_CHOICES
from core.models import TimeStampedModel


class PerformanceMetricType(TimeStampedModel):
    class Category(models.TextChoices):
        SPEED = "speed", "Speed"
        ENDURANCE = "endurance", "Endurance"
        STRENGTH = "strength", "Strength"
        TECHNIQUE = "technique", "Technique"
        RECOVERY = "recovery", "Recovery"
        OTHER = "other", "Other"

    name = models.CharField(max_length=100, unique=True)
    unit = models.CharField(max_length=20, choices=UNIT_CHOICES)
    category = models.CharField(max_length=50, blank=True, choices=Category)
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
