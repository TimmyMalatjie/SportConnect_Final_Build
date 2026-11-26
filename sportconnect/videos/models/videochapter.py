from django.db import models
from core.models import TimeStampedModel
from .video import Video


class VideoChapter(TimeStampedModel):
    video = models.ForeignKey(Video, on_delete=models.CASCADE, related_name="chapters")
    title = models.CharField(max_length=200)
    starts_at_seconds = models.PositiveIntegerField()
    position = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["position"]

    def __str__(self):
        return self.title


