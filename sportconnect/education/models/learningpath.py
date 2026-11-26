from django.conf import settings
from django.db import models
from django.urls import reverse
from core.models import TimeStampedModel, VisibilityModel
from core.seo import unique_slug
from education.managers import LearningPathManager

class LearningPath(TimeStampedModel, VisibilityModel):
    objects = LearningPathManager()

    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    description = models.TextField(blank=True)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="learning_paths",
    )
    sport = models.ForeignKey(
        "taxonomy.Sport", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="learning_paths",
    )
    estimated_hours = models.DecimalField(max_digits=6, decimal_places=1, default=0)
    skill_level = models.CharField(
        max_length=15,
        choices=[
            ("beginner", "Beginner"),
            ("intermediate", "Intermediate"),
            ("advanced", "Advanced"),
        ],
        default="beginner",
    )
    expert_verified = models.BooleanField(default=False)

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(self, self.title)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("education:learningpath_detail", kwargs={"slug": self.slug})

    def __str__(self):
        return self.title


