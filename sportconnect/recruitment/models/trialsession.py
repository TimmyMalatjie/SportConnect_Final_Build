from django.db import models
from core.models import TimeStampedModel
from .recruitmentpost import RecruitmentPost


class TrialSession(TimeStampedModel):
    post = models.ForeignKey(
        RecruitmentPost, on_delete=models.CASCADE, related_name="trial_sessions"
    )
    title = models.CharField(max_length=200)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField(null=True, blank=True)
    venue = models.ForeignKey(
        "locations.Venue", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="trial_sessions",
    )
    capacity = models.PositiveIntegerField(default=0)
    status = models.CharField(
        max_length=20,
        choices=[("scheduled", "Scheduled"), ("completed", "Completed"), ("cancelled", "Cancelled")],
        default="scheduled",
    )

    def __str__(self):
        return self.title


