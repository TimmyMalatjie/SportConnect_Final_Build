
from django.db import models
from core.models import TimeStampedModel


class Medication(TimeStampedModel):
    class Frequency(models.TextChoices):
        DAILY = "daily", "Daily"
        TWICE_DAILY = "twice_daily", "Twice daily"
        THREE_TIMES_DAILY = "three_times_daily", "Three times daily"
        WEEKLY = "weekly", "Weekly"
        AS_NEEDED = "as_needed", "As needed"
        OTHER = "other", "Other"

    medical_profile = models.ForeignKey(
        "MedicalProfile",
        on_delete=models.CASCADE,
        related_name="medications",
    )
    name = models.CharField(max_length=200)
    dosage = models.CharField(max_length=100, blank=True)
    frequency = models.CharField(max_length=100, blank=True, choices=Frequency)
    started_on = models.DateField(null=True, blank=True)
    ended_on = models.DateField(null=True, blank=True)
    is_current = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name
