from django.conf import settings
from django.db import models
from core.models import TimeStampedModel, VisibilityModel
from core.seo import unique_slug
from education.managers import QuizManager

class Quiz(TimeStampedModel, VisibilityModel):
    objects = QuizManager()

    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    description = models.TextField(blank=True)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="quizzes"
    )
    passing_score = models.DecimalField(max_digits=5, decimal_places=2, default=70)
    time_limit_minutes = models.PositiveIntegerField(null=True, blank=True)

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(self, self.title)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title

    class Meta:
        verbose_name_plural = "Quizes"
        ordering = ["-created_at"]


