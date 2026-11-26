from django.conf import settings
from django.db import models

from core.models import TimeStampedModel


class MentorshipPairing(TimeStampedModel):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        PAUSED = "paused", "Paused"
        ENDED = "ended", "Ended"

    mentor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="mentorships_given",
    )
    mentee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="mentorships_received",
    )
    status = models.CharField(
        max_length=10, choices=Status, default=Status.ACTIVE
    )
    started_on = models.DateField(null=True, blank=True)
    focus = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["mentor", "mentee"], name="uniq_mentorship_mentor_mentee"
            )
        ]

    def __str__(self):
        return f"{self.mentor} mentors {self.mentee}"
