from django.conf import settings
from django.db import models

from core.constants import UNIT_CHOICES
from core.models import TimeStampedModel


class RecoveryMetric(TimeStampedModel):
    class Metric(models.TextChoices):
        HRV = "hrv", "HRV"
        RESTING_HR = "resting_hr", "Resting heart rate"
        STRAIN = "strain", "Strain"
        READINESS = "readiness", "Readiness"
        SLEEP_SCORE = "sleep_score", "Sleep score"
        STRESS = "stress", "Stress"
        OTHER = "other", "Other"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="recovery_metrics",
    )
    metric = models.CharField(max_length=50, choices=Metric)
    recorded_on = models.DateField()
    value = models.DecimalField(max_digits=10, decimal_places=3)
    unit = models.CharField(max_length=20, blank=True, choices=UNIT_CHOICES)

    class Meta:
        ordering = ["-recorded_on"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "metric", "recorded_on"],
                name="uniq_recoverymetric_user_metric_date",
            )
        ]
        indexes = [
            models.Index(fields=["user", "recorded_on"]),
        ]

    def __str__(self):
        return f"{self.metric} {self.value} {self.unit} on {self.recorded_on}"
