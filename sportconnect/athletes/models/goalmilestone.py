
from django.db import models
from core.models import TimeStampedModel


class GoalMilestone(TimeStampedModel):
    goal = models.ForeignKey(
        "Goal", on_delete=models.CASCADE, related_name="milestones"
    )
    title = models.CharField(max_length=200)
    target_value = models.DecimalField(
        max_digits=10, decimal_places=3, null=True, blank=True
    )
    completed_on = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.title} for {self.goal}"

    def mark_completed(self, on=None):
        from django.utils import timezone

        self.completed_on = on or timezone.localdate()
        self.save(update_fields=["completed_on", "updated_at"])
