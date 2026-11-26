from django.conf import settings
from django.db import models

from core.models import TimeStampedModel


class PhysioSessionNote(TimeStampedModel):
    medical_profile = models.ForeignKey(
        "MedicalProfile",
        on_delete=models.CASCADE,
        related_name="physio_session_notes",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="physio_session_notes",
    )
    session_on = models.DateField()
    notes = models.TextField()

    class Meta:
        ordering = ["-session_on"]

    def __str__(self):
        return f"Physio note on {self.session_on} for {self.medical_profile}"
