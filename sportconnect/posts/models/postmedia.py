
from core.models import TimeStampedModel

from .post import Post


from django.db import models
class PostMedia(TimeStampedModel):
    post = models.ForeignKey(
        Post, on_delete=models.CASCADE, related_name="media_items"
    )
    media = models.ForeignKey(
        "media.MediaAsset",
        on_delete=models.CASCADE,
        related_name="post_media_items",
    )
    position = models.PositiveIntegerField(default=0)
    pair_with = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="paired_with",
    )

    class Meta:
        verbose_name_plural = "Post Media"
        ordering = ["position", "created_at"]

    def __str__(self):
        return f"Media on post {self.post_id} (position {self.position})"
