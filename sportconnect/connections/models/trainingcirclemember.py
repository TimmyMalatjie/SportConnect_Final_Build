from django.conf import settings
from django.db import models

from core.models import TimeStampedModel

from .trainingcircle import TrainingCircle


class TrainingCircleMember(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACTIVE = "active", "Active"
        LEFT = "left", "Left"
        REMOVED = "removed", "Removed"

    class Role(models.TextChoices):
        ADMIN = "admin", "Admin"
        MEMBER = "member", "Member"

    circle = models.ForeignKey(
        TrainingCircle, on_delete=models.CASCADE, related_name="members"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="training_circle_memberships",
    )
    status = models.CharField(
        max_length=10, choices=Status, default=Status.ACTIVE
    )
    role = models.CharField(
        max_length=10, choices=Role, default=Role.MEMBER
    )
    joined_on = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["circle", "user"],
                name="uniq_tcmember_circle_user",
            )
        ]

    def __str__(self):
        return f"{self.user} in {self.circle} ({self.status})"
