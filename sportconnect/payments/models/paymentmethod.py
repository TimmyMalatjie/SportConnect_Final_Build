from django.conf import settings
from django.db import models

from core.fields import EncryptedTextField
from core.models import TimeStampedModel


class PaymentMethod(TimeStampedModel):
    """A tokenized payment instrument owned by a user.

    The provider token is stored encrypted; raw card data never touches
    the platform. Used for subscription auto-renewal and, later, one-click
    repeat purchases.
    """

    class Provider(models.TextChoices):
        STUB = "stub", "Stub"
        PAYFAST = "payfast", "PayFast"
        OZOW = "ozow", "Ozow"

    class CardBrand(models.TextChoices):
        VISA = "visa", "Visa"
        MASTERCARD = "mastercard", "Mastercard"
        AMEX = "amex", "American Express"
        DISCOVER = "discover", "Discover"
        OTHER = "other", "Other"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="payment_methods",
    )
    provider = models.CharField(max_length=50, choices=Provider)
    provider_token = EncryptedTextField()
    # Deterministic lookup hash so dedupe queries work despite encryption.
    token_lookup = models.CharField(max_length=64, blank=True, db_index=True)
    card_brand = models.CharField(max_length=30, blank=True, choices=CardBrand)
    card_last4 = models.CharField(max_length=4, blank=True)
    expiry_month = models.PositiveSmallIntegerField(null=True, blank=True)
    expiry_year = models.PositiveSmallIntegerField(null=True, blank=True)
    is_default = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-is_default", "-created_at"]

    def __str__(self):
        label = self.card_brand or self.provider
        if self.card_last4:
            label = f"{label} •••• {self.card_last4}"
        return f"{label} ({self.owner})"

    @property
    def display_label(self):
        label = self.card_brand or self.provider
        if self.card_last4:
            label = f"{label} •••• {self.card_last4}"
        if self.expiry_month and self.expiry_year:
            label = f"{label} (exp {self.expiry_month:02d}/{self.expiry_year % 100:02d})"
        return label
