from django.db import models

from core.models import TimeStampedModel


class WearableWebhookEvent(TimeStampedModel):
    provider = models.CharField(max_length=20)
    external_id = models.CharField(max_length=255)
    event_type = models.CharField(max_length=100)
    payload = models.JSONField(default=dict)
    is_processed = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["provider", "external_id"],
                name="uniq_wearwebhook_provider_ext",
            )
        ]

    def __str__(self):
        return f"{self.provider}:{self.event_type} ({self.external_id})"
