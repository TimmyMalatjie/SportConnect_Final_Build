from django.db import models
from core.models import TimeStampedModel
from .streampoll import StreamPoll


class StreamPollOption(TimeStampedModel):
    poll = models.ForeignKey(StreamPoll, on_delete=models.CASCADE, related_name="options")
    text = models.CharField(max_length=200)
    position = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["position"]

    def __str__(self):
        return self.text


