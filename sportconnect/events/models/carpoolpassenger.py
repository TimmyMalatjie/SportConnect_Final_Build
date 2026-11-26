from django.conf import settings
from django.db import models

from core.models import TimeStampedModel

from .carpooloffer import CarpoolOffer


class CarpoolPassenger(TimeStampedModel):
    offer = models.ForeignKey(
        CarpoolOffer, on_delete=models.CASCADE, related_name="passengers"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="carpool_passenger_seats",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["offer", "user"], name="uniq_carpoolpassenger_offer_user"
            )
        ]

    def __str__(self):
        return f"{self.user} in {self.offer}"
