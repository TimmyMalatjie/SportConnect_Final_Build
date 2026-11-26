from django.conf import settings
from django.db import models

from core.models import TimeStampedModel

from .learningpath import LearningPath
from .learningpathstep import LearningPathStep


class LearningPathEnrollment(TimeStampedModel):
    """A user's enrollment in a learning path with per-step progress."""

    path = models.ForeignKey(
        LearningPath, on_delete=models.CASCADE, related_name="enrollments"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="learning_path_enrollments",
    )
    completed_steps = models.ManyToManyField(
        LearningPathStep, blank=True, related_name="completed_by"
    )
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["path", "user"], name="uniq_pathenrollment_path_user"
            )
        ]
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user} in {self.path}"
