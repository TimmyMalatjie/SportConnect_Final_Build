from django.conf import settings
from django.db import models
from core.models import TimeStampedModel, VisibilityModel
from videos.managers import VideoPlaylistManager

class VideoPlaylist(TimeStampedModel, VisibilityModel):
    objects = VideoPlaylistManager()

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="video_playlists"
    )
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.name


