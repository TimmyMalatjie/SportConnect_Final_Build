from django.conf import settings
from django.contrib.contenttypes.fields import GenericRelation
from django.db import models
from django.urls import reverse

from core.models import GeoTaggedModel, TimeStampedModel


class Route(TimeStampedModel, GeoTaggedModel):
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200, unique=True, blank=True)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="routes"
    )
    safety_ratings = GenericRelation(
        "locations.SafetyRating",
        content_type_field="content_type",
        object_id_field="object_id",
        related_query_name="safety_ratings",
    )
    description = models.TextField(blank=True)
    distance_km = models.DecimalField(
        max_digits=6, decimal_places=2, null=True, blank=True
    )
    path_points = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            from django.utils.text import slugify

            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("locations:route_detail", kwargs={"slug": self.slug})
