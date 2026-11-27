from django.db import models

from core.constants import UNIT_CHOICES
from core.models import TimeStampedModel


class WorkoutEntry(TimeStampedModel):
    session = models.ForeignKey(
        "WorkoutSession", on_delete=models.CASCADE, related_name="entries"
    )
    exercise = models.ForeignKey(
        "Exercise", on_delete=models.CASCADE, related_name="workout_entries"
    )
    set_number = models.PositiveIntegerField(default=1)
    reps = models.PositiveIntegerField(null=True, blank=True)
    weight = models.DecimalField(
        max_digits=8, decimal_places=2, null=True, blank=True
    )
    unit = models.CharField(max_length=20, blank=True, choices=UNIT_CHOICES)
    duration_seconds = models.PositiveIntegerField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        verbose_name_plural = "Workout Entries"
        ordering = ["set_number", "created_at"]

    def __str__(self):
        return f"{self.exercise} set {self.set_number} in {self.session}"
