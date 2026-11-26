from django.conf import settings
from django.db import models
from django.utils import timezone

from core.models import TimeStampedModel

from .event import Event


class ResultCertificate(TimeStampedModel):
    event = models.ForeignKey(
        Event, on_delete=models.CASCADE, related_name="result_certificates"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="result_certificates",
    )
    certificate_number = models.CharField(max_length=50, unique=True)
    issued_on = models.DateField(default=timezone.localdate)
    file = models.ForeignKey(
        "media.MediaAsset",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="result_certificates",
    )

    class Meta:
        ordering = ["-issued_on"]

    def __str__(self):
        return f"Certificate {self.certificate_number} for {self.user}"
