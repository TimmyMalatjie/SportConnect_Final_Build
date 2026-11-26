from django.conf import settings
from django.db import models
from django.urls import reverse
from core.models import SeoModel, TimeStampedModel, VisibilityModel
from core.seo import unique_slug
from .articlecategory import ArticleCategory
from education.managers import ArticleManager


class Article(TimeStampedModel, VisibilityModel, SeoModel):
    objects = ArticleManager()

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        SCHEDULED = "scheduled", "Scheduled"
        PUBLISHED = "published", "Published"
        ARCHIVED = "archived", "Archived"

    class SkillLevel(models.TextChoices):
        BEGINNER = "beginner", "Beginner"
        INTERMEDIATE = "intermediate", "Intermediate"
        ADVANCED = "advanced", "Advanced"

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="articles"
    )
    category = models.ForeignKey(
        ArticleCategory, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="articles",
    )
    title = models.CharField(max_length=250)
    slug = models.SlugField(max_length=280, unique=True, blank=True)
    excerpt = models.TextField(blank=True)
    body = models.TextField()
    cover_asset = models.ForeignKey(
        "media.MediaAsset", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="article_covers",
    )
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.DRAFT)
    published_at = models.DateTimeField(null=True, blank=True)
    read_minutes = models.PositiveIntegerField(default=1)
    view_count = models.PositiveIntegerField(default=0)
    skill_level = models.CharField(
        max_length=15,
        choices=SkillLevel,
        default=SkillLevel.BEGINNER,
    )
    topic = models.CharField(max_length=100, blank=True)
    sport = models.ForeignKey(
        "taxonomy.Sport",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="education_articles",
    )
    expert_verified = models.BooleanField(default=False)

    class Meta:
        ordering = ["-published_at", "-created_at"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(self, self.title)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("education:article_detail", kwargs={"slug": self.slug})

    def __str__(self):
        return self.title


