from django.conf import settings
from django.db import models

from core.models import TimeStampedModel

from .video import Video


class VideoProgress(TimeStampedModel):
    """Per-user watch position for a video (resume / continue watching)."""

    video = models.ForeignKey(
        Video, on_delete=models.CASCADE, related_name="watch_progress"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="video_progress",
    )
    position_seconds = models.PositiveIntegerField(default=0)
    duration_seconds = models.PositiveIntegerField(null=True, blank=True)
    completed = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["video", "user"], name="uniq_videoprogress_video_user"
            )
        ]

    def __str__(self):
        return f"{self.user} – {self.video} @ {self.position_seconds}s"
