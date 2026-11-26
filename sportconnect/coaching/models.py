from django.conf import settings
from django.db import models

from core.models import TimeStampedModel


class CoachingRelationship(TimeStampedModel):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        PAUSED = "paused", "Paused"
        ENDED = "ended", "Ended"

    class Focus(models.TextChoices):
        PERFORMANCE = "performance", "Performance"
        REHABILITATION = "rehabilitation", "Rehabilitation"
        GENERAL = "general", "General fitness"

    coach = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="coaching_clients",
    )
    client = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="coaching_relationships",
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    focus = models.CharField(max_length=30, choices=Focus.choices, default=Focus.GENERAL)
    started_on = models.DateField(null=True, blank=True)
    ended_on = models.DateField(null=True, blank=True)
    goals = models.TextField(blank=True)
    rate_amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    rate_currency_code = models.CharField(max_length=3, default="ZAR")

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["coach", "client"], name="uniq_coaching_pair")]

    def __str__(self):
        return f"{self.coach} -> {self.client}"


class TrainingPlanAssignment(TimeStampedModel):
    relationship = models.ForeignKey(
        CoachingRelationship, on_delete=models.CASCADE, related_name="plan_assignments"
    )
    plan = models.ForeignKey(
        "training.TrainingPlan", on_delete=models.CASCADE,
        related_name="coaching_assignments",
    )
    assigned_on = models.DateField(null=True, blank=True)
    due_on = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=[("assigned","Assigned"),("in_progress","In progress"),("completed","Completed"),("abandoned","Abandoned")],
        default="assigned",
    )

    def __str__(self):
        return f"{self.plan} for {self.relationship.client}"


class ClientNote(TimeStampedModel):
    relationship = models.ForeignKey(
        CoachingRelationship, on_delete=models.CASCADE, related_name="client_notes"
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="client_notes_written",
    )
    body = models.TextField()
    is_private = models.BooleanField(default=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Note by {self.author}"


class ClientMilestone(TimeStampedModel):
    relationship = models.ForeignKey(
        CoachingRelationship, on_delete=models.CASCADE, related_name="milestones"
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    achieved_on = models.DateField(null=True, blank=True)
    achieved = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title
