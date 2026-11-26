from django.db import models

from core.models import TimeStampedModel


class TrainingPlan(TimeStampedModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        ACTIVE = "active", "Active"
        COMPLETED = "completed", "Completed"
        ARCHIVED = "archived", "Archived"

    profile = models.ForeignKey(
        "profiles.Profile",
        on_delete=models.CASCADE,
        related_name="training_plans",
    )
    coach = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="coached_training_plans",
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    sport = models.ForeignKey(
        "taxonomy.Sport",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="training_plans",
    )
    status = models.CharField(
        max_length=10, choices=Status, default=Status.DRAFT
    )
    starts_on = models.DateField(null=True, blank=True)
    ends_on = models.DateField(null=True, blank=True)
    is_template = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title

    def mark_active(self):
        self.status = self.Status.ACTIVE
        self.save(update_fields=["status", "updated_at"])
