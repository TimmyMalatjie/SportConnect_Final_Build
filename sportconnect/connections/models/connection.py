from django.conf import settings
from django.db import models

from core.models import TimeStampedModel


class Connection(TimeStampedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="connections",
    )
    partner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="connection_partners",
    )
    connected_on = models.DateField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "partner"], name="uniq_connection_user_partner"
            )
        ]

    def __str__(self):
        return f"{self.user} <-> {self.partner}"
