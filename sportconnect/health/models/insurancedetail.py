
from django.db import models
from core.models import TimeStampedModel


class InsuranceDetail(TimeStampedModel):
    medical_profile = models.ForeignKey(
        "MedicalProfile",
        on_delete=models.CASCADE,
        related_name="insurance_details",
    )
    provider_name = models.CharField(max_length=200)
    medical_scheme = models.CharField(max_length=200, blank=True)
    policy_number = models.CharField(max_length=100, blank=True)
    member_number = models.CharField(max_length=100, blank=True)

    class Meta:
        ordering = ["provider_name"]

    def __str__(self):
        return f"{self.provider_name} ({self.medical_profile})"
