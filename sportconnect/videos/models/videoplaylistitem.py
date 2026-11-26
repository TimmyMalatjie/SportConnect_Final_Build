from django.db import models
from core.models import TimeStampedModel
from .video import Video
from .videoplaylist import VideoPlaylist


class VideoPlaylistItem(TimeStampedModel):
    playlist = models.ForeignKey(VideoPlaylist, on_delete=models.CASCADE, related_name="items")
    video = models.ForeignKey(Video, on_delete=models.CASCADE, related_name="playlist_items")
    position = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["position"]
        constraints = [models.UniqueConstraint(fields=["playlist", "video"], name="uniq_playlist_video")]

    def __str__(self):
        return f"{self.playlist}: {self.video}"


