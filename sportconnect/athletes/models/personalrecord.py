
from django.db import models
from core.constants import UNIT_CHOICES
from core.models import TimeStampedModel


class PersonalRecord(TimeStampedModel):
    profile = models.ForeignKey(
        "profiles.Profile",
        on_delete=models.CASCADE,
        related_name="personal_records",
    )
    metric_type = models.ForeignKey(
        "PerformanceMetricType",
        on_delete=models.CASCADE,
        related_name="personal_records",
    )
    achieved_on = models.DateField()
    value = models.DecimalField(max_digits=10, decimal_places=3)
    unit = models.CharField(max_length=20, choices=UNIT_CHOICES)
    is_verified = models.BooleanField(default=False)
    official_result_url = models.URLField(blank=True)
    timing_chip_id = models.CharField(max_length=100, blank=True)

    class Meta:
        ordering = ["-achieved_on"]
        constraints = [
            models.UniqueConstraint(
                fields=["profile", "metric_type"], name="uniq_pr_profile_metric"
            )
        ]

    def __str__(self):
        return f"{self.profile}: {self.metric_type.name} {self.value} {self.unit}"
