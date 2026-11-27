from django.conf import settings
from django.db import models

from core.constants import UNIT_CHOICES
from core.models import TimeStampedModel

from .challenge import Challenge


class ChallengeParticipation(TimeStampedModel):
    class Status(models.TextChoices):
        JOINED = "joined", "Joined"
        COMPLETED = "completed", "Completed"
        WITHDRAWN = "withdrawn", "Withdrawn"
        DISQUALIFIED = "disqualified", "Disqualified"

    challenge = models.ForeignKey(
        Challenge, on_delete=models.CASCADE, related_name="participations"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="challenge_participations",
    )
    status = models.CharField(
        max_length=15, choices=Status, default=Status.JOINED
    )
    joined_on = models.DateField(null=True, blank=True)
    progress_value = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    progress_unit = models.CharField(max_length=20, blank=True, choices=UNIT_CHOICES)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["challenge", "user"], name="uniq_challpart_challenge_user"
            )
        ]

    def __str__(self):
        return f"{self.user} in {self.challenge} ({self.status})"
