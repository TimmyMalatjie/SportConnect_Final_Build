from django.conf import settings
from django.db import models

from core.fields import EncryptedTextField
from core.models import TimeStampedModel


class PayoutDetail(TimeStampedModel):
    """Banking details a payee provides for manual EFT payouts.

    Owner-editable only; staff see it on the payout approval screen. The
    account number is encrypted at rest. Never exposed on public pages.
    """

    class AccountType(models.TextChoices):
        CURRENT = "current", "Current account"
        SAVINGS = "savings", "Savings account"
        CHEQUE = "cheque", "Cheque account"
        TRANSMISSION = "transmission", "Transmission account"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="payout_detail",
    )
    bank_name = models.CharField(max_length=100)
    account_holder = models.CharField(max_length=150)
    account_number = EncryptedTextField()
    branch_code = models.CharField(max_length=20)
    account_type = models.CharField(
        max_length=15, choices=AccountType.choices, default=AccountType.CURRENT
    )
    reference = models.CharField(
        max_length=100,
        blank=True,
        help_text="Payment reference the bank should use (e.g. username or member number).",
    )

    def __str__(self):
        return f"PayoutDetail for {self.user} ({self.bank_name})"
