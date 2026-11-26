
from django.db import models
from core.models import TimeStampedModel


class Vaccination(TimeStampedModel):
    medical_profile = models.ForeignKey(
        "MedicalProfile",
        on_delete=models.CASCADE,
        related_name="vaccinations",
    )
    name = models.CharField(max_length=200)
    administered_on = models.DateField()
    next_due_on = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["-administered_on"]

    def __str__(self):
        return f"{self.name} on {self.administered_on}"
