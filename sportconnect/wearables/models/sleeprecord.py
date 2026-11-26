from django.conf import settings
from django.db import models

from core.models import TimeStampedModel


class SleepRecord(TimeStampedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sleep_records",
    )
    recorded_on = models.DateField()
    duration_minutes = models.PositiveIntegerField(null=True, blank=True)
    quality = models.PositiveSmallIntegerField(null=True, blank=True)

    class Meta:
        ordering = ["-recorded_on"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "recorded_on"], name="uniq_sleeprec_user_date"
            )
        ]

    def __str__(self):
        return f"Sleep {self.duration_minutes}min on {self.recorded_on}"
