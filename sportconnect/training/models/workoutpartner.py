from django.conf import settings
from django.db import models

from core.models import TimeStampedModel


class WorkoutPartner(TimeStampedModel):
    session = models.ForeignKey(
        "WorkoutSession", on_delete=models.CASCADE, related_name="partners"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="workout_partners",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["session", "user"], name="uniq_workoutpartner_session_user"
            )
        ]

    def __str__(self):
        return f"{self.user} partnered {self.session}"
