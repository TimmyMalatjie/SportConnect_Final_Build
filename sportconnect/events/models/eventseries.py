from django.conf import settings
from django.db import models
from django.urls import reverse

from core.models import TimeStampedModel
from core.seo import unique_slug


class EventSeries(TimeStampedModel):
    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200, unique=True, blank=True)
    description = models.TextField(blank=True)
    organizer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="event_series",
    )

    class Meta:
        verbose_name_plural = "Event Series"
        ordering = ["title"]

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(self, self.title)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("events:eventseries_detail", kwargs={"slug": self.slug})
