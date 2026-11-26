from django.db import models
from django.utils.text import slugify

from core.models import TimeStampedModel


class Exercise(TimeStampedModel):
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200, unique=True, blank=True)
    sport = models.ForeignKey(
        "taxonomy.Sport",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="exercises",
    )
    muscle_group = models.CharField(max_length=100, blank=True)
    description = models.TextField(blank=True)
    instructions = models.TextField(blank=True)
    video = models.ForeignKey(
        "media.MediaAsset",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="exercise_videos",
    )

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)
