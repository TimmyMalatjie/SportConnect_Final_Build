
from django.db import models
from .base import HealthRecordModel


class MedicalProfile(HealthRecordModel):
    profile = models.OneToOneField(
        "profiles.Profile",
        on_delete=models.CASCADE,
        related_name="medical_profile",
    )
    blood_type = models.CharField(max_length=5, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        verbose_name = "medical profile"
        verbose_name_plural = "medical profiles"

    def __str__(self):
        return f"MedicalProfile for {self.profile}"
