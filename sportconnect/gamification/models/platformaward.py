from django.conf import settings
from django.db import models
from core.models import TimeStampedModel


class PlatformAward(TimeStampedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="platform_awards"
    )
    title = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    awarded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="platform_awards_given",
    )
    awarded_on = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["-awarded_on", "-created_at"]

    def __str__(self):
        return f"{self.title} -> {self.user}"
