from django.db import models
from django.urls import reverse

from core.models import GeoTaggedModel, TimeStampedModel

from .suburb import Suburb


class Venue(TimeStampedModel, GeoTaggedModel):
    class VenueType(models.TextChoices):
        GYM = "gym", "Gym"
        TRACK = "track", "Track"
        POOL = "pool", "Pool"
        PARK = "park", "Park"
        SPORTS_CENTRE = "sports_centre", "Sports centre"
        STUDIO = "studio", "Studio"
        OTHER = "other", "Other facility"

    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200, unique=True, blank=True)
    venue_type = models.CharField(
        max_length=20,
        choices=VenueType.choices,
        default=VenueType.OTHER,
    )
    suburb = models.ForeignKey(
        Suburb, on_delete=models.CASCADE, related_name="venues"
    )
    address = models.CharField(max_length=255, blank=True)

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
        return reverse("locations:venue_detail", kwargs={"pk": self.pk})
