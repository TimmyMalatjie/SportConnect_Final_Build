from django.conf import settings
from django.db import models

from core.models import TimeStampedModel


class Payout(TimeStampedModel):
    """Money owed to a professional payee, paid out manually or via provider.

    Created from captured payments (e.g. bookings, event registrations).
    Platform commission is tracked separately on Commission rows.
    """

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PROCESSING = "processing", "Processing"
        PAID = "paid", "Paid"
        FAILED = "failed", "Failed"
        CANCELLED = "cancelled", "Cancelled"

    payee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="payouts",
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency_code = models.CharField(max_length=3, default="ZAR")
    status = models.CharField(
        max_length=15, choices=Status.choices, default=Status.PENDING
    )
    period_start = models.DateField(null=True, blank=True)
    period_end = models.DateField(null=True, blank=True)
    reference = models.CharField(max_length=100, blank=True)
    notes = models.TextField(blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    paid_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payouts_processed",
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Payout {self.payee} {self.amount} {self.currency_code} ({self.status})"
