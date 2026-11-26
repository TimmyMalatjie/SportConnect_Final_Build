
from core.models import TimeStampedModel

from .team import Team


from django.db import models
class Season(TimeStampedModel):
    team = models.ForeignKey(
        Team, on_delete=models.CASCADE, related_name="seasons"
    )
    name = models.CharField(max_length=100)
    starts_on = models.DateField(null=True, blank=True)
    ends_on = models.DateField(null=True, blank=True)
    is_current = models.BooleanField(default=False)

    class Meta:
        ordering = ["-starts_on"]
        constraints = [
            models.UniqueConstraint(
                fields=["team", "name"], name="uniq_season_team_name"
            )
        ]

    def __str__(self):
        return f"{self.name} ({self.team})"
