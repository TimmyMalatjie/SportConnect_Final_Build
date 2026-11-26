from django.conf import settings
from django.db import models

from .base import HealthRecordModel


class MedicalClearance(HealthRecordModel):
    medical_profile = models.ForeignKey(
        "MedicalProfile",
        on_delete=models.CASCADE,
        related_name="medical_clearances",
    )
    cleared_for = models.CharField(max_length=200)
    issued_on = models.DateField()
    expires_on = models.DateField(null=True, blank=True)
    practitioner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="issued_medical_clearances",
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-issued_on"]

    def __str__(self):
        return f"Clearance for {self.cleared_for} issued {self.issued_on}"
