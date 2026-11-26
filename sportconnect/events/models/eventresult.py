from django.conf import settings
from django.db import models

from core.models import TimeStampedModel

from .event import Event


class EventResult(TimeStampedModel):
    event = models.ForeignKey(
        Event, on_delete=models.CASCADE, related_name="results"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="event_results",
    )
    position = models.PositiveIntegerField(null=True, blank=True)
    finish_time = models.DurationField(null=True, blank=True)
    is_personal_best = models.BooleanField(default=False)

    class Meta:
        ordering = ["position", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["event", "user"], name="uniq_eventresult_event_user"
            )
        ]

    def __str__(self):
        return f"{self.user} – {self.event} (P{self.position})"
