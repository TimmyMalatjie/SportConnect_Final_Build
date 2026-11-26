from django.conf import settings
from django.db import models

from core.models import TimeStampedModel
from .payment import Payment


class Commission(TimeStampedModel):
    """Platform commission earned on a captured payment.

    rate_percent is snapshotted at record time so later plan changes do not
    rewrite history.
    """

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        INVOICED = "invoiced", "Invoiced"
        SETTLED = "settled", "Settled"
        WAIVED = "waived", "Waived"

    payment = models.ForeignKey(
        Payment, on_delete=models.CASCADE, related_name="commissions"
    )
    payee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="commissions_earned",
    )
    gross_amount = models.DecimalField(max_digits=12, decimal_places=2)
    rate_percent = models.DecimalField(max_digits=5, decimal_places=2)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency_code = models.CharField(max_length=3, default="ZAR")
    status = models.CharField(
        max_length=15, choices=Status.choices, default=Status.PENDING
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Commission {self.amount} {self.currency_code} on payment {self.payment_id}"
