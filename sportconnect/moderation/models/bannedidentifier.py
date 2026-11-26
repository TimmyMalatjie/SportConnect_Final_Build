from django.db import models
from core.models import TimeStampedModel


class BannedIdentifier(TimeStampedModel):
    class Kind(models.TextChoices):
        EMAIL = "email", "Email"
        PHONE = "phone", "Phone"
        USERNAME = "username", "Username"
        DEVICE = "device", "Device"

    kind = models.CharField(max_length=15, choices=Kind.choices)
    value = models.CharField(max_length=300)
    reason = models.CharField(max_length=300, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["kind", "value"], name="uniq_banned_identifier")]

    def __str__(self):
        return f"{self.kind}:{self.value}"


