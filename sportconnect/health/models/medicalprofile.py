
from django.db import models
from .base import HealthRecordModel


class MedicalProfile(HealthRecordModel):
    class BloodType(models.TextChoices):
        A_POSITIVE = "A+", "A+"
        A_NEGATIVE = "A-", "A-"
        B_POSITIVE = "B+", "B+"
        B_NEGATIVE = "B-", "B-"
        AB_POSITIVE = "AB+", "AB+"
        AB_NEGATIVE = "AB-", "AB-"
        O_POSITIVE = "O+", "O+"
        O_NEGATIVE = "O-", "O-"
        UNKNOWN = "unknown", "Unknown"

    profile = models.OneToOneField(
        "profiles.Profile",
        on_delete=models.CASCADE,
        related_name="medical_profile",
    )
    blood_type = models.CharField(max_length=10, blank=True, choices=BloodType)
    notes = models.TextField(blank=True)

    class Meta:
        verbose_name = "medical profile"
        verbose_name_plural = "medical profiles"

    def __str__(self):
        return f"MedicalProfile for {self.profile}"
