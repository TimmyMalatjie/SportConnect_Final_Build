from django.db import models
from core.models import TimeStampedModel
from .article import Article
from .learningpath import LearningPath


class LearningPathStep(TimeStampedModel):
    path = models.ForeignKey(
        LearningPath, on_delete=models.CASCADE, related_name="steps"
    )
    position = models.PositiveIntegerField()
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    article = models.ForeignKey(
        Article, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="learning_steps",
    )
    video = models.ForeignKey(
        "videos.Video", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="learning_steps",
    )

    class Meta:
        ordering = ["position"]
        constraints = [models.UniqueConstraint(fields=["path", "position"], name="uniq_path_step_position")]

    def __str__(self):
        return f"{self.path}: {self.title}"


