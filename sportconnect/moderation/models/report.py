from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone
from django.contrib.contenttypes.models import ContentType
from django.contrib.contenttypes.fields import GenericForeignKey
from core.models import TimeStampedModel


class Report(TimeStampedModel):
    class Reason(models.TextChoices):
        SPAM = "spam", "Spam"
        HARASSMENT = "harassment", "Harassment or bullying"
        HATE_SPEECH = "hate_speech", "Hate speech"
        INAPPROPRIATE = "inappropriate", "Inappropriate content"
        IMPERSONATION = "impersonation", "Impersonation"
        BODY_SHAMING = "body_shaming", "Body shaming or appearance mockery"
        BULLYING = "bullying", "Bullying or targeted abuse"
        PED_PROMOTION = "ped_promotion", "Promoting performance-enhancing drugs"
        COMMUNITY_GUIDELINES = "community_guidelines", "Community guidelines violation"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        UNDER_REVIEW = "under_review", "Under review"
        RESOLVED = "resolved", "Resolved"
        DISMISSED = "dismissed", "Dismissed"

    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reports_made"
    )
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveBigIntegerField()
    target = GenericForeignKey("content_type", "object_id")
    reason = models.CharField(max_length=20, choices=Reason.choices)
    details = models.TextField(blank=True)
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.OPEN)
    moderation_case = models.ForeignKey(
        "ModerationCase", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="reports",
    )

    class Meta:
        ordering = ["-created_at"]

    # Triage SLA: high-severity reasons must be reviewed within 24h,
    # everything else within 72h of being filed.
    HIGH_PRIORITY_REASONS = {
        Reason.HATE_SPEECH,
        Reason.HARASSMENT,
        Reason.BULLYING,
        Reason.BODY_SHAMING,
        Reason.PED_PROMOTION,
        Reason.IMPERSONATION,
    }
    SLA_HOURS_HIGH = 24
    SLA_HOURS_STANDARD = 72

    @property
    def sla_deadline(self):
        hours = self.SLA_HOURS_HIGH if self.reason in self.HIGH_PRIORITY_REASONS else self.SLA_HOURS_STANDARD
        return self.created_at + timedelta(hours=hours)

    @property
    def sla_breached(self):
        if self.status in (self.Status.RESOLVED, self.Status.DISMISSED):
            return False
        return timezone.now() > self.sla_deadline

    def __str__(self):
        return f"Report {self.reason} on {self.target}"


