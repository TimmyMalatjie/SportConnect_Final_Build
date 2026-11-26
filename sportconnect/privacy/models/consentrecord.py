from django.conf import settings
from django.db import models

from core.models import TimeStampedModel


class ConsentRecord(TimeStampedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="consent_records"
    )
    consent_type = models.CharField(max_length=50)
    is_granted = models.BooleanField(default=True)
    version = models.CharField(max_length=20, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.consent_type} for {self.user}"
