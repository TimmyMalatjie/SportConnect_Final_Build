from django.db import models
from core.models import TimeStampedModel


class Leaderboard(TimeStampedModel):
    class Scope(models.TextChoices):
        GLOBAL = "global", "Global"
        SPORT = "sport", "Sport"
        COMMUNITY = "community", "Community"
        TEAM = "team", "Team"
        LOCAL = "local", "Local"

    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=120, unique=True)
    scope = models.CharField(max_length=15, choices=Scope.choices, default=Scope.GLOBAL)
    scope_object_type = models.CharField(max_length=50, blank=True)
    scope_object_id = models.PositiveBigIntegerField(null=True, blank=True)
    period = models.CharField(
        max_length=10,
        choices=[("all_time","All time"),("weekly","Weekly"),("monthly","Monthly")],
        default="all_time",
    )

    def __str__(self):
        return self.name


