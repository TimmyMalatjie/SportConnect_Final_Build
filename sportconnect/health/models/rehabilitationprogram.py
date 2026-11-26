
from django.db import models
from core.models import TimeStampedModel


class RehabilitationProgram(TimeStampedModel):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        COMPLETED = "completed", "Completed"
        PAUSED = "paused", "Paused"

    medical_profile = models.ForeignKey(
        "MedicalProfile",
        on_delete=models.CASCADE,
        related_name="rehabilitation_programs",
    )
    name = models.CharField(max_length=200)
    goal = models.TextField(blank=True)
    starts_on = models.DateField(null=True, blank=True)
    ends_on = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=10, choices=Status, default=Status.ACTIVE
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} ({self.medical_profile})"
