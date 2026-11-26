from django.conf import settings
from django.db import models

from core.models import TimeStampedModel

from .volunteershift import VolunteerShift


class VolunteerSignup(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        CONFIRMED = "confirmed", "Confirmed"
        CANCELLED = "cancelled", "Cancelled"

    shift = models.ForeignKey(
        VolunteerShift, on_delete=models.CASCADE, related_name="signups"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="volunteer_signups",
    )
    status = models.CharField(
        max_length=10, choices=Status, default=Status.PENDING
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["shift", "user"], name="uniq_volunteersignup_shift_user"
            )
        ]

    def __str__(self):
        return f"{self.user} – {self.shift} ({self.status})"
