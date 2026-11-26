from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils.text import slugify

from core.models import GeoTaggedModel, TimeStampedModel, VisibilityModel
from communities.managers import CommunityManager


class Community(TimeStampedModel, VisibilityModel, GeoTaggedModel):
    objects = CommunityManager()

    class CommunityType(models.TextChoices):
        SPORT = "sport", "Sport"
        DISCIPLINE = "discipline", "Discipline"
        LOCATION = "location", "Location"
        GOAL = "goal", "Goal"
        SPECIALIZED = "specialized", "Specialized"
        ADAPTIVE = "adaptive", "Adaptive"
        HUB = "hub", "Hub"

    class JoinPolicy(models.TextChoices):
        PUBLIC = "public", "Public"
        REQUEST = "request", "Request"
        INVITE_ONLY = "invite_only", "Invite Only"

    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200, unique=True, blank=True)
    community_type = models.CharField(max_length=15, choices=CommunityType)
    join_policy = models.CharField(
        max_length=15, choices=JoinPolicy, default=JoinPolicy.PUBLIC
    )
    description = models.TextField(blank=True)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="owned_communities",
    )
    cover_image = models.ForeignKey(
        "media.MediaAsset",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="community_cover_images",
    )
    member_count = models.PositiveIntegerField(default=0)
    sport = models.ForeignKey(
        "taxonomy.Sport",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="communities",
    )
    interests = models.ManyToManyField(
        "taxonomy.Interest", blank=True, related_name="communities"
    )
    province = models.ForeignKey(
        "locations.Province",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="communities",
    )
    city = models.ForeignKey(
        "locations.City",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="communities",
    )
    suburb = models.ForeignKey(
        "locations.Suburb",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="communities",
    )
    venue = models.ForeignKey(
        "locations.Venue",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="communities",
    )

    class Meta:
        verbose_name_plural = "Communities"
        ordering = ["name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("communities:community_detail", kwargs={"slug": self.slug})
