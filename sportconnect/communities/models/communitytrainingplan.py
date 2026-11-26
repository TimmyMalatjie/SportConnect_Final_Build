from django.conf import settings
from django.db import models

from core.models import TimeStampedModel

from .community import Community


class CommunityTrainingPlan(TimeStampedModel):
    """Links a TrainingPlan shared into a community."""
    community = models.ForeignKey(
        Community, on_delete=models.CASCADE, related_name="training_plans"
    )
    training_plan = models.ForeignKey(
        "training.TrainingPlan", on_delete=models.CASCADE,
        related_name="community_shares",
    )
    shared_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="community_training_plan_shares",
    )
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["community", "training_plan"],
                name="uniq_communitytrainingplan_community_plan",
            )
        ]

    def __str__(self):
        return f"{self.training_plan} in {self.community}"
