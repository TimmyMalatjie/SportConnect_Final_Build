from django.conf import settings
from django.db import models
from django.utils import timezone

from core.models import TimeStampedModel


class HealthDataShare(TimeStampedModel):
    class AccessLevel(models.TextChoices):
        VIEW = "view", "View only"
        CONTRIBUTE = "contribute", "View & contribute"

    medical_profile = models.ForeignKey(
        "MedicalProfile",
        on_delete=models.CASCADE,
        related_name="data_shares",
    )
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="shared_health_data",
    )
    purpose = models.CharField(max_length=200)
    granted_on = models.DateField(default=timezone.localdate)
    revoked_on = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    expires_on = models.DateField(null=True, blank=True)
    data_scope = models.JSONField(default=dict, blank=True)
    access_level = models.CharField(
        max_length=15,
        choices=AccessLevel.choices,
        default=AccessLevel.VIEW,
    )
    emergency_access = models.BooleanField(default=False)

    class Meta:
        ordering = ["-granted_on"]

    def __str__(self):
        return f"{self.medical_profile} shared with {self.recipient}"

    def revoke(self, on=None):
        self.revoked_on = on or timezone.localdate()
        self.is_active = False
        self.save(update_fields=["revoked_on", "is_active", "updated_at"])

    @property
    def is_current(self):
        return (
            self.is_active
            and self.revoked_on is None
            and (
                self.expires_on is None
                or self.expires_on >= timezone.localdate()
            )
        )
