from django.conf import settings
from django.db import models

from core.models import TimeStampedModel


class Mute(TimeStampedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="mutes",
    )
    muted = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="muted_by",
    )

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "muted"], name="uniq_mute_user_muted"
            )
        ]

    def __str__(self):
        return f"{self.user} muted {self.muted}"
