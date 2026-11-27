from django.db import models

from core.constants import UNIT_CHOICES
from core.models import TimeStampedModel


class PlannedSessionExercise(TimeStampedModel):
    session = models.ForeignKey(
        "PlannedSession", on_delete=models.CASCADE, related_name="exercises"
    )
    exercise = models.ForeignKey(
        "Exercise",
        on_delete=models.CASCADE,
        related_name="planned_session_exercises",
    )
    target_sets = models.PositiveIntegerField(null=True, blank=True)
    target_reps = models.PositiveIntegerField(null=True, blank=True)
    target_weight = models.DecimalField(
        max_digits=8, decimal_places=2, null=True, blank=True
    )
    unit = models.CharField(max_length=20, blank=True, choices=UNIT_CHOICES)
    position = models.PositiveIntegerField(default=0)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["position", "created_at"]
        verbose_name_plural = "Planned Session Exercises"

    def __str__(self):
        return f"{self.exercise} in {self.session}"
