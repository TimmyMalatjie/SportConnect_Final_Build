from django.conf import settings
from django.db import models

from core.models import TimeStampedModel


class ParentalConsent(TimeStampedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="parental_consents",
    )
    parent = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="consented_minors",
    )
    guardian_name = models.CharField(max_length=200, blank=True)
    consented_on = models.DateField()

    class Meta:
        ordering = ["-consented_on"]

    def __str__(self):
        return f"Parental consent for {self.user}"
