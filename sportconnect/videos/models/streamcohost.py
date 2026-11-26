from django.conf import settings
from django.db import models
from core.models import TimeStampedModel
from .livestream import LiveStream


class StreamCoHost(TimeStampedModel):
    stream = models.ForeignKey(LiveStream, on_delete=models.CASCADE, related_name="co_hosts")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="stream_co_hosting"
    )
    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="stream_invites_sent",
    )
    status = models.CharField(
        max_length=15,
        choices=[("invited","Invited"),("accepted","Accepted"),("declined","Declined")],
        default="invited",
    )

    class Meta:
        constraints = [models.UniqueConstraint(fields=["stream", "user"], name="uniq_stream_cohost")]

    def __str__(self):
        return f"{self.user} on {self.stream}"


