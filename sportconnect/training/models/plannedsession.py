from django.db import models

from core.models import TimeStampedModel


class PlannedSession(TimeStampedModel):
    plan = models.ForeignKey(
        "TrainingPlan", on_delete=models.CASCADE, related_name="planned_sessions"
    )
    phase = models.ForeignKey(
        "TrainingPhase",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="planned_sessions",
    )
    title = models.CharField(max_length=200)
    scheduled_on = models.DateField(null=True, blank=True)
    position = models.PositiveIntegerField(default=0)
    duration_minutes = models.PositiveIntegerField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["position", "scheduled_on"]

    def __str__(self):
        return self.title
