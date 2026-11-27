
from django.db import models
from core.constants import SOURCE_CHOICES, UNIT_CHOICES
from core.models import TimeStampedModel


class PerformanceMetric(TimeStampedModel):
    profile = models.ForeignKey(
        "profiles.Profile",
        on_delete=models.CASCADE,
        related_name="performance_metrics",
    )
    metric_type = models.ForeignKey(
        "PerformanceMetricType",
        on_delete=models.CASCADE,
        related_name="measurements",
    )
    recorded_on = models.DateField()
    value = models.DecimalField(max_digits=10, decimal_places=3)
    unit = models.CharField(max_length=20, choices=UNIT_CHOICES)
    source = models.CharField(max_length=50, blank=True, choices=SOURCE_CHOICES)

    class Meta:
        ordering = ["-recorded_on"]

    def __str__(self):
        return f"{self.metric_type.name}: {self.value} {self.unit} on {self.recorded_on}"
