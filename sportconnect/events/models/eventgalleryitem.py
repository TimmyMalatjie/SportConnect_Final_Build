from django.db import models

from core.models import TimeStampedModel

from .event import Event


class EventGalleryItem(TimeStampedModel):
    event = models.ForeignKey(
        Event, on_delete=models.CASCADE, related_name="gallery_items"
    )
    media = models.ForeignKey(
        "media.MediaAsset",
        on_delete=models.CASCADE,
        related_name="event_gallery_items",
    )
    caption = models.CharField(max_length=300, blank=True)
    position = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["position", "-created_at"]

    def __str__(self):
        return f"Gallery item for {self.event}"
