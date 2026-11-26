from django.db import models

from core.models import TimeStampedModel

from .event import Event


class VolunteerShift(TimeStampedModel):
    event = models.ForeignKey(
        Event, on_delete=models.CASCADE, related_name="volunteer_shifts"
    )
    title = models.CharField(max_length=200)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    slots = models.PositiveIntegerField()

    class Meta:
        ordering = ["starts_at"]

    def __str__(self):
        return f"{self.title} at {self.event}"
