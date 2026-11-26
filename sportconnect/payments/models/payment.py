import uuid
from django.conf import settings
from django.db import models
from core.models import TimeStampedModel
from .subscriptionplan import SubscriptionPlan


class Payment(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PAID = "paid", "Paid"
        FAILED = "failed", "Failed"
        REFUNDED = "refunded", "Refunded"
        PARTIALLY_REFUNDED = "partially_refunded", "Partially refunded"

    class Purpose(models.TextChoices):
        BOOKING = "booking", "Booking"
        EVENT_REGISTRATION = "event_registration", "Event registration"
        SUBSCRIPTION = "subscription", "Subscription"
        DONATION = "donation", "Donation"
        CHALLENGE_FUNDRAISER = "challenge_fundraiser", "Challenge fundraiser"
        SHOP_ORDER = "shop_order", "Shop order"
        INVOICE = "invoice", "Invoice"
        PACKAGE = "package", "Service package"
        OTHER = "other", "Other"

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    payer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="payments_made",
    )
    payee = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="payments_received",
    )
    purpose = models.CharField(max_length=30, choices=Purpose.choices, default=Purpose.OTHER)
    status = models.CharField(max_length=25, choices=Status.choices, default=Status.PENDING)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency_code = models.CharField(max_length=3, default="ZAR")
    provider = models.CharField(max_length=50, blank=True)
    provider_reference = models.CharField(max_length=200, blank=True)
    description = models.CharField(max_length=300, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    fulfilled_at = models.DateTimeField(null=True, blank=True)
    reversal_processed_at = models.DateTimeField(null=True, blank=True)
    failure_reason = models.CharField(max_length=300, blank=True)
    subscription_plan = models.ForeignKey(
        SubscriptionPlan, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="payments",
    )
    livestream = models.ForeignKey(
        "videos.LiveStream", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="donations",
    )
    challenge_fundraiser = models.ForeignKey(
        "challenges.ChallengeFundraiser", on_delete=models.SET_NULL,
        null=True, blank=True, related_name="payments",
    )
    invoice = models.ForeignKey(
        "payments.Invoice", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="payments",
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Payment {self.public_id} {self.amount} {self.currency_code}"


