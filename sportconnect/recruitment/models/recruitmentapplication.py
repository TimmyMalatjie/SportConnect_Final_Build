from django.conf import settings
from django.db import models
from core.models import TimeStampedModel
from .recruitmentpost import RecruitmentPost


class RecruitmentApplication(TimeStampedModel):
    class Status(models.TextChoices):
        SUBMITTED = "submitted", "Submitted"
        IN_REVIEW = "in_review", "In review"
        TRIAL_INVITED = "trial_invited", "Trial invited"
        ACCEPTED = "accepted", "Accepted"
        REJECTED = "rejected", "Rejected"
        WITHDRAWN = "withdrawn", "Withdrawn"

    post = models.ForeignKey(
        RecruitmentPost, on_delete=models.CASCADE, related_name="applications"
    )
    applicant = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="recruitment_applications",
    )
    status = models.CharField(max_length=30, choices=Status.choices, default=Status.SUBMITTED)
    message = models.TextField(blank=True)
    position = models.CharField(max_length=100, blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_applications",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["post", "applicant"], name="uniq_application_post_applicant"
            )
        ]
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.applicant} -> {self.post}"


