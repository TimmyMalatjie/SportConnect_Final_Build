from django.utils import timezone

from core.models import TimeStampedModel

from .season import Season
from .team import Team


from django.db import models
class Fixture(TimeStampedModel):
    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Scheduled"
        IN_PROGRESS = "in_progress", "In Progress"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"
        POSTPONED = "postponed", "Postponed"

    season = models.ForeignKey(
        Season,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="fixtures",
    )
    home_team = models.ForeignKey(
        Team, on_delete=models.CASCADE, related_name="home_fixtures"
    )
    away_team = models.ForeignKey(
        Team, on_delete=models.CASCADE, related_name="away_fixtures"
    )
    starts_at = models.DateTimeField()
    venue = models.ForeignKey(
        "locations.Venue",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="fixtures",
    )
    status = models.CharField(
        max_length=15, choices=Status, default=Status.SCHEDULED
    )
    home_score = models.PositiveIntegerField(null=True, blank=True)
    away_score = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        ordering = ["starts_at"]

    def __str__(self):
        return f"{self.home_team} vs {self.away_team} at {self.starts_at:%Y-%m-%d}"

    def mark_completed(self, home_score=None, away_score=None):
        self.status = self.Status.COMPLETED
        self.home_score = home_score
        self.away_score = away_score
        self.save(
            update_fields=[
                "status", "home_score", "away_score", "updated_at"
            ]
        )
