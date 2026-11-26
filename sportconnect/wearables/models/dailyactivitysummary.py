from django.conf import settings
from django.db import models

from core.models import TimeStampedModel


class DailyActivitySummary(TimeStampedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="daily_activity_summaries",
    )
    date = models.DateField()
    steps = models.PositiveIntegerField(default=0)
    distance_m = models.DecimalField(
        max_digits=10, decimal_places=2, default=0
    )
    calories = models.PositiveIntegerField(default=0)
    active_minutes = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name_plural = "Daily Activity Summaries"
        ordering = ["-date"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "date"], name="uniq_dailyact_user_date"
            ),
            models.CheckConstraint(
                condition=models.Q(distance_m__gte=0),
                name="chk_dailyact_distance_nonneg",
            ),
        ]

    def __str__(self):
        return f"{self.user} activity on {self.date}"
