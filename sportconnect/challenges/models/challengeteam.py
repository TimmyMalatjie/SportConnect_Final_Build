from django.db import models

from core.models import TimeStampedModel

from .challenge import Challenge


class ChallengeTeam(TimeStampedModel):
    challenge = models.ForeignKey(
        Challenge, on_delete=models.CASCADE, related_name="teams"
    )
    team = models.ForeignKey(
        "teams.Team",
        on_delete=models.CASCADE,
        related_name="challenge_teams",
    )
    joined_on = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["challenge", "team"], name="uniq_challteam_challenge_team"
            )
        ]

    def __str__(self):
        return f"{self.team} in {self.challenge}"
