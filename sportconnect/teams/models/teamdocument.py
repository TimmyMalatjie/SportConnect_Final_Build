
from core.models import TimeStampedModel

from .team import Team


from django.db import models
class TeamDocument(TimeStampedModel):
    class Category(models.TextChoices):
        CONTRACT = "contract", "Contract"
        PLAYBOOK = "playbook", "Playbook"
        MEDICAL = "medical", "Medical"
        MINUTES = "minutes", "Minutes"
        PHOTO = "photo", "Photo"
        OTHER = "other", "Other"

    team = models.ForeignKey(
        Team, on_delete=models.CASCADE, related_name="documents"
    )
    title = models.CharField(max_length=200)
    document = models.ForeignKey(
        "media.MediaAsset",
        on_delete=models.CASCADE,
        related_name="team_documents",
    )
    category = models.CharField(max_length=50, blank=True, choices=Category)
    position = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["position", "title"]

    def __str__(self):
        return f"{self.title} ({self.team})"
