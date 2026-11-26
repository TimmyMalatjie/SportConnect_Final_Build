from django.conf import settings
from django.db import models

from core.models import TimeStampedModel

from .teamtrainingsession import TeamTrainingSession


class AttendanceRecord(TimeStampedModel):
    class Status(models.TextChoices):
        ATTENDED = "attended", "Attended"
        ABSENT = "absent", "Absent"
        LATE = "late", "Late"
        EXCUSED = "excused", "Excused"

    session = models.ForeignKey(
        TeamTrainingSession,
        on_delete=models.CASCADE,
        related_name="attendance_records",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="attendance_records",
    )
    status = models.CharField(
        max_length=10, choices=Status, default=Status.ATTENDED
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["session", "user"], name="uniq_attendance_session_user"
            )
        ]

    def __str__(self):
        return f"{self.user} {self.status} at {self.session}"
