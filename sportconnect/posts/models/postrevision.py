from django.db import models
from django.utils import timezone

from core.models import TimeStampedModel

from .post import Post


from django.conf import settings
class PostRevision(TimeStampedModel):
    post = models.ForeignKey(
        Post, on_delete=models.CASCADE, related_name="revisions"
    )
    body = models.TextField()
    edited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="post_revisions",
    )
    edited_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-edited_at"]

    def __str__(self):
        return f"Revision of post {self.post_id} at {self.edited_at}"
