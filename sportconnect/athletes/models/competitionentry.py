
from django.db import models
from core.models import TimeStampedModel


class CompetitionEntry(TimeStampedModel):
    class Status(models.TextChoices):
        REGISTERED = "registered", "Registered"
        CONFIRMED = "confirmed", "Confirmed"
        COMPLETED = "completed", "Completed"
        WITHDRAWN = "withdrawn", "Withdrawn"
        CANCELLED = "cancelled", "Cancelled"

    profile = models.ForeignKey(
        "profiles.Profile",
        on_delete=models.CASCADE,
        related_name="competition_entries",
    )
    event = models.ForeignKey(
        "events.Event",
        on_delete=models.CASCADE,
        related_name="athlete_entries",
    )
    status = models.CharField(
        max_length=10, choices=Status, default=Status.REGISTERED
    )
    bib_number = models.CharField(max_length=20, blank=True)
    placement = models.PositiveIntegerField(null=True, blank=True)
    result_notes = models.TextField(blank=True)

    class Meta:
        verbose_name_plural = "Competition Entries"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["profile", "event"], name="uniq_compentry_profile_event"
            )
        ]

    def __str__(self):
        return f"{self.profile} at {self.event} ({self.status})"
