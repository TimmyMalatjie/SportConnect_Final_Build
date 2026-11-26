from django.conf import settings
from django.db import models

from core.models import TimeStampedModel


class ConnectionRequest(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACCEPTED = "accepted", "Accepted"
        DECLINED = "declined", "Declined"
        CANCELLED = "cancelled", "Cancelled"

    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="connection_requests_sent",
    )
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="connection_requests_received",
    )
    message = models.TextField(blank=True)
    status = models.CharField(
        max_length=10, choices=Status, default=Status.PENDING
    )

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["sender", "recipient"],
                name="uniq_connreq_sender_recipient",
            )
        ]

    def __str__(self):
        return f"ConnectionRequest {self.sender} -> {self.recipient} ({self.status})"
