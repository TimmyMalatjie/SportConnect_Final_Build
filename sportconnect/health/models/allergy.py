
from django.db import models
from core.models import TimeStampedModel


class Allergy(TimeStampedModel):
    class Severity(models.TextChoices):
        MILD = "mild", "Mild"
        MODERATE = "moderate", "Moderate"
        SEVERE = "severe", "Severe"

    medical_profile = models.ForeignKey(
        "MedicalProfile",
        on_delete=models.CASCADE,
        related_name="allergies",
    )
    substance = models.CharField(max_length=200)
    severity = models.CharField(
        max_length=10, choices=Severity, default=Severity.MILD
    )
    notes = models.TextField(blank=True)

    class Meta:
        verbose_name_plural = "Allergies"
        ordering = ["substance"]

    def __str__(self):
        return f"{self.substance} ({self.severity})"
