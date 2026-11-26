
from django.db import models
from core.models import TimeStampedModel


class RehabilitationLog(TimeStampedModel):
    program = models.ForeignKey(
        "RehabilitationProgram",
        on_delete=models.CASCADE,
        related_name="logs",
    )
    logged_on = models.DateField()
    exercises_done = models.TextField(blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-logged_on"]

    def __str__(self):
        return f"Rehab log on {self.logged_on} for {self.program}"
