from django.conf import settings
from django.db import models

from core.models import TimeStampedModel

from .team import Team


class TeamMembership(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACTIVE = "active", "Active"
        LEFT = "left", "Left"
        REMOVED = "removed", "Removed"
        BANNED = "banned", "Banned"

    class Role(models.TextChoices):
        CAPTAIN = "captain", "Captain"
        PLAYER = "player", "Player"
        COACH = "coach", "Coach"
        MANAGER = "manager", "Manager"

    team = models.ForeignKey(
        Team, on_delete=models.CASCADE, related_name="memberships"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="team_memberships",
    )
    role = models.CharField(max_length=10, choices=Role, default=Role.PLAYER)
    status = models.CharField(
        max_length=10, choices=Status, default=Status.PENDING
    )
    jersey_number = models.PositiveSmallIntegerField(null=True, blank=True)
    joined_on = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["team", "user"], name="uniq_teammember_team_user"
            )
        ]

    def __str__(self):
        return f"{self.user} – {self.team} ({self.role}, {self.status})"
