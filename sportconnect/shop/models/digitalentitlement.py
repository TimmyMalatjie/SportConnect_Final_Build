from django.conf import settings
from django.db import models

from core.models import TimeStampedModel

from .orderitem import OrderItem


class DigitalEntitlement(TimeStampedModel):
    """Grants a buyer access to a digital asset purchased in an order."""

    order_item = models.OneToOneField(
        OrderItem, on_delete=models.CASCADE, related_name="entitlement"
    )
    buyer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="digital_entitlements",
    )
    asset = models.ForeignKey(
        "media.MediaAsset",
        on_delete=models.CASCADE,
        related_name="entitlements",
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.buyer} – {self.asset_id}"
