from django.conf import settings
from django.db import models
from core.models import TimeStampedModel
from .moderationcase import ModerationCase


class Appeal(TimeStampedModel):
    class Status(models.TextChoices):
        SUBMITTED = "submitted", "Submitted"
        UNDER_REVIEW = "under_review", "Under review"
        UPHELD = "upheld", "Upheld"
        OVERTURNED = "overturned", "Overturned"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="appeals"
    )
    moderation_case = models.ForeignKey(
        ModerationCase, on_delete=models.CASCADE, related_name="appeals"
    )
    body = models.TextField()
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.SUBMITTED)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="appeals_reviewed",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Appeal by {self.user} on case {self.moderation_case_id}"


