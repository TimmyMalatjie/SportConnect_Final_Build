from django.conf import settings
from django.db import models
from core.models import TimeStampedModel
from .badge import Badge


class BadgeAward(TimeStampedModel):
    badge = models.ForeignKey(Badge, on_delete=models.CASCADE, related_name="awards")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="badge_awards"
    )
    awarded_at = models.DateTimeField(auto_now_add=True)
    reason = models.CharField(max_length=200, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["badge", "user"], name="uniq_badge_award")]
        ordering = ["-awarded_at"]

    def __str__(self):
        return f"{self.user} earned {self.badge}"


