from django.conf import settings
from django.db import models

from core.models import TimeStampedModel

from .event import Event


class CarpoolOffer(TimeStampedModel):
    event = models.ForeignKey(
        Event, on_delete=models.CASCADE, related_name="carpool_offers"
    )
    driver = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="carpool_offers",
    )
    leaves_at = models.DateTimeField()
    leaves_from = models.CharField(max_length=200, blank=True)
    seats_available = models.PositiveIntegerField()
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["leaves_at"]

    def __str__(self):
        return f"Carpool to {self.event} by {self.driver}"
