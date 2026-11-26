from django.conf import settings
from django.db import models
from core.models import TimeStampedModel
from .payment import Payment
from .paymentmethod import PaymentMethod
from .subscriptionplan import SubscriptionPlan


class Subscription(TimeStampedModel):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        PAST_DUE = "past_due", "Past due"
        CANCELLED = "cancelled", "Cancelled"
        EXPIRED = "expired", "Expired"

    subscriber = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="subscriptions"
    )
    plan = models.ForeignKey(
        SubscriptionPlan, on_delete=models.PROTECT, related_name="subscriptions"
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    current_period_start = models.DateTimeField(null=True, blank=True)
    current_period_end = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    auto_renew = models.BooleanField(default=False)
    next_charge_at = models.DateTimeField(null=True, blank=True)
    payment_method = models.ForeignKey(
        PaymentMethod, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="subscriptions",
    )
    dunning_attempts = models.PositiveSmallIntegerField(default=0)
    payment = models.ForeignKey(
        Payment, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="subscriptions",
    )

    class Meta:
        ordering = ["-created_at"]

    @property
    def is_current(self):
        """Active or past-due and still inside the paid period (cancelled subs keep access until period end)."""
        from django.utils import timezone
        if self.status not in (self.Status.ACTIVE, self.Status.PAST_DUE):
            return False
        return self.current_period_end is None or self.current_period_end > timezone.now()

    def __str__(self):
        return f"{self.subscriber} - {self.plan}"


