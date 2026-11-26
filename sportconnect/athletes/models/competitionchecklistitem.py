
from django.db import models
from core.models import TimeStampedModel


class CompetitionChecklistItem(TimeStampedModel):
    entry = models.ForeignKey(
        "CompetitionEntry",
        on_delete=models.CASCADE,
        related_name="checklist_items",
    )
    title = models.CharField(max_length=200)
    position = models.PositiveIntegerField(default=0)
    is_completed = models.BooleanField(default=False)

    class Meta:
        ordering = ["position", "created_at"]

    def __str__(self):
        return f"{self.title} ({self.entry})"
