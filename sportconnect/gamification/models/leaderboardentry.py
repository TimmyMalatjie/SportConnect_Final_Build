from django.conf import settings
from django.db import models
from core.models import TimeStampedModel
from .leaderboard import Leaderboard


class LeaderboardEntry(TimeStampedModel):
    leaderboard = models.ForeignKey(Leaderboard, on_delete=models.CASCADE, related_name="entries")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="leaderboard_entries"
    )
    score = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    rank = models.PositiveIntegerField(null=True, blank=True)
    metric_snapshot = models.JSONField(default=dict, blank=True)

    class Meta:
        verbose_name_plural = "Leaderboard Entries"
        constraints = [models.UniqueConstraint(fields=["leaderboard", "user"], name="uniq_leaderboard_entry")]
        ordering = ["rank", "-score"]

    def __str__(self):
        return f"{self.user} #{self.rank} on {self.leaderboard}"


