from django.conf import settings
from django.db import models

from core.models import TimeStampedModel

from .venue import Venue


class VenueCheckIn(TimeStampedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="venue_checkins",
    )
    venue = models.ForeignKey(
        Venue, on_delete=models.CASCADE, related_name="checkins"
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user} at {self.venue}"
