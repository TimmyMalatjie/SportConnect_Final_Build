from django.conf import settings
from django.db import models
from core.models import TimeStampedModel


class ModerationCase(TimeStampedModel):
    class Status(models.TextChoices):
        OPEN = "open", "Open"
        IN_REVIEW = "in_review", "In review"
        ACTIONED = "actioned", "Actioned"
        DISMISSED = "dismissed", "Dismissed"
        ESCALATED = "escalated", "Escalated"

    subject_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="moderation_cases", null=True, blank=True,
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="moderation_cases_assigned",
    )
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.OPEN)
    summary = models.TextField(blank=True)
    priority = models.PositiveSmallIntegerField(default=2)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Case {self.pk} ({self.status})"


