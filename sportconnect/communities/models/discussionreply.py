from django.conf import settings
from django.db import models

from core.models import TimeStampedModel

from .discussionthread import DiscussionThread


class DiscussionReply(TimeStampedModel):
    thread = models.ForeignKey(
        DiscussionThread, on_delete=models.CASCADE, related_name="replies"
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="discussion_replies",
    )
    body = models.TextField()
    edited_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name_plural = "Discussion Replies"
        ordering = ["created_at"]

    def __str__(self):
        return f"Reply by {self.author} on {self.thread}"
