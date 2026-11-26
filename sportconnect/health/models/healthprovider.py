from django.conf import settings
from django.db import models

from core.models import TimeStampedModel


class HealthProvider(TimeStampedModel):
    class ProviderType(models.TextChoices):
        PHYSIO = "physio", "Physiotherapist"
        NUTRITIONIST = "nutritionist", "Nutritionist"
        DOCTOR = "doctor", "Doctor"
        BIOKINETICIST = "biokineticist", "Biokineticist"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="health_provider_profile",
    )
    provider_type = models.CharField(max_length=20, choices=ProviderType)
    practice_name = models.CharField(max_length=200, blank=True)
    specializations = models.TextField(blank=True)
    is_verified = models.BooleanField(default=False)
    treatment_modalities = models.JSONField(default=list, blank=True)
    clinic_name = models.CharField(max_length=200, blank=True)
    clinic_address = models.CharField(max_length=255, blank=True)
    clinic_phone = models.CharField(max_length=50, blank=True)
    clinic_email = models.EmailField(blank=True)
    insurance_information = models.TextField(blank=True)
    telemedicine_available = models.BooleanField(default=False)

    class Meta:
        ordering = ["practice_name", "user__username"]

    def __str__(self):
        return f"{self.get_provider_type_display()}: {self.user}"
