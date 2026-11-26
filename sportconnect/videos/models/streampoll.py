from django.db import models
from core.models import TimeStampedModel
from .livestream import LiveStream


class StreamPoll(TimeStampedModel):
    stream = models.ForeignKey(LiveStream, on_delete=models.CASCADE, related_name="polls")
    question = models.CharField(max_length=300)
    is_active = models.BooleanField(default=False)
    closes_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return self.question


