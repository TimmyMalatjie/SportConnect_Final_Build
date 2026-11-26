from django.conf import settings
from django.db import models

from core.models import TimeStampedModel


class CollaborationRequest(TimeStampedModel):
    class Purpose(models.TextChoices):
        SPONSORSHIP = "sponsorship", "Sponsorship"
        BRAND_PARTNERSHIP = "brand_partnership", "Brand partnership"
        MEDIA_INTERVIEW = "media_interview", "Media or interview"
        FITNESS_BUSINESS = "fitness_business", "Fitness business collaboration"
        MENTORSHIP = "mentorship", "Mentorship"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACCEPTED = "accepted", "Accepted"
        DECLINED = "declined", "Declined"

    requester = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="collaboration_requests_sent",
    )
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="collaboration_requests_received",
    )
    purpose = models.CharField(max_length=20, choices=Purpose)
    message = models.TextField(blank=True)
    status = models.CharField(
        max_length=10,
        choices=Status,
        default=Status.PENDING,
    )

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["requester", "recipient", "purpose"],
                name="uniq_collab_requester_recipient_purpose",
            )
        ]

    def __str__(self):
        return f"{self.get_purpose_display()} request: {self.requester} -> {self.recipient}"
