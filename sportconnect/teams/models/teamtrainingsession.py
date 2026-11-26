from django.conf import settings
from django.db import models

from core.models import TimeStampedModel

from .team import Team


class TeamTrainingSession(TimeStampedModel):
    team = models.ForeignKey(
        Team, on_delete=models.CASCADE, related_name="training_sessions"
    )
    title = models.CharField(max_length=200)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField(null=True, blank=True)
    venue = models.ForeignKey(
        "locations.Venue",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="team_training_sessions",
    )
    coach = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="coached_team_sessions",
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-starts_at"]

    def __str__(self):
        return f"{self.title} ({self.team})"
