from django.db import models
from django.utils import timezone

from core.models import TimeStampedModel


class WorkoutSession(TimeStampedModel):
    profile = models.ForeignKey(
        "profiles.Profile",
        on_delete=models.CASCADE,
        related_name="workout_sessions",
    )
    planned_session = models.ForeignKey(
        "PlannedSession",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="workout_sessions",
    )
    title = models.CharField(max_length=200, blank=True)
    started_at = models.DateTimeField(default=timezone.now)
    ended_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-started_at"]

    def __str__(self):
        return f"{self.profile} session at {self.started_at:%Y-%m-%d %H:%M}"

    @property
    def is_finished(self):
        return self.ended_at is not None

    @property
    def set_count(self):
        return self.entries.count()

    @property
    def total_volume(self):
        total = 0.0
        for entry in self.entries.all():
            if entry.weight is not None and entry.reps is not None:
                total += float(entry.weight) * entry.reps
        return total

    def finish(self):
        self.ended_at = timezone.now()
        self.save(update_fields=["ended_at", "updated_at"])
