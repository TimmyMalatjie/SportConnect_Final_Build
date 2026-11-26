from django.conf import settings
from django.db import models
from core.models import TimeStampedModel
from .streampoll import StreamPoll
from .streampolloption import StreamPollOption


class StreamPollVote(TimeStampedModel):
    poll = models.ForeignKey(StreamPoll, on_delete=models.CASCADE, related_name="votes")
    option = models.ForeignKey(StreamPollOption, on_delete=models.CASCADE, related_name="votes")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="poll_votes"
    )

    class Meta:
        constraints = [models.UniqueConstraint(fields=["poll", "user"], name="uniq_poll_vote")]

    def __str__(self):
        return f"{self.user} voted {self.option}"
