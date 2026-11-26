from django.db import models
from core.models import TimeStampedModel
from .payment import Payment


class PaymentWebhookEvent(TimeStampedModel):
    provider = models.CharField(max_length=50)
    event_type = models.CharField(max_length=100)
    dedupe_key = models.CharField(max_length=200, blank=True)
    payload = models.JSONField(default=dict)
    payment = models.ForeignKey(
        Payment, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="webhook_events",
    )
    processed = models.BooleanField(default=False)
    processed_at = models.DateTimeField(null=True, blank=True)
    error = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["provider", "dedupe_key"],
                name="uniq_paymentwebhookevent_provider_dedupe",
                condition=~models.Q(dedupe_key=""),
            )
        ]

    def __str__(self):
        return f"{self.provider}:{self.event_type}"
