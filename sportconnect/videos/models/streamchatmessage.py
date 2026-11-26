from django.conf import settings
from django.db import models
from core.models import TimeStampedModel
from .livestream import LiveStream


class StreamChatMessage(TimeStampedModel):
    stream = models.ForeignKey(LiveStream, on_delete=models.CASCADE, related_name="chat_messages")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="stream_messages"
    )
    body = models.TextField()
    is_pinned = models.BooleanField(default=False)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.author}: {self.body[:60]}"


