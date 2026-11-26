from django.conf import settings
from django.db import models
from django.utils import timezone

from core.fields import EncryptedTextField
from core.models import TimeStampedModel


class WearableConnection(TimeStampedModel):
    class Status(models.TextChoices):
        CONNECTED = "connected", "Connected"
        EXPIRED = "expired", "Expired"
        ERROR = "error", "Error"
        DISCONNECTED = "disconnected", "Disconnected"

    class Provider(models.TextChoices):
        STRAVA = "strava", "Strava"
        GARMIN = "garmin", "Garmin"
        FITBIT = "fitbit", "Fitbit"
        APPLE_HEALTH = "apple_health", "Apple Health"
        SAMSUNG_HEALTH = "samsung_health", "Samsung Health"
        POLAR = "polar", "Polar"
        SUUNTO = "suunto", "Suunto"
        COROS = "coros", "Coros"
        WHOOP = "whoop", "Whoop"
        MYFITNESSPAL = "myfitnesspal", "MyFitnessPal"
        CRONOMETER = "cronometer", "Cronometer"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="wearable_connections",
    )
    provider = models.CharField(max_length=20, choices=Provider)
    external_id = models.CharField(max_length=255)
    status = models.CharField(
        max_length=15, choices=Status, default=Status.CONNECTED
    )
    access_token = EncryptedTextField(blank=True)
    refresh_token = EncryptedTextField(blank=True)
    token_expires_at = models.DateTimeField(null=True, blank=True)
    last_synced_at = models.DateTimeField(null=True, blank=True)
    auto_post_activities = models.BooleanField(default=False)

    class Meta:
        ordering = ["provider"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "provider", "external_id"],
                name="uniq_wearconn_user_provider_ext",
            )
        ]

    def __str__(self):
        return f"{self.provider} for {self.user} ({self.status})"

    def mark_synced(self):
        self.last_synced_at = timezone.now()
        self.save(update_fields=["last_synced_at", "updated_at"])

    def disconnect(self):
        self.status = self.Status.DISCONNECTED
        self.access_token = ""
        self.refresh_token = ""
        self.token_expires_at = None
        self.save(
            update_fields=[
                "status",
                "access_token",
                "refresh_token",
                "token_expires_at",
                "updated_at",
            ]
        )
