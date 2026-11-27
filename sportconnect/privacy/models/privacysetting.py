from django.conf import settings
from django.db import models

from core.models import TimeStampedModel, VisibilityModel


class PrivacySetting(TimeStampedModel):
    class LocationSharing(models.TextChoices):
        NONE = "none", "Do not share"
        APPROXIMATE = "approximate", "Approximate location"
        PRECISE = "precise", "Precise location"

    class ContentVisibility(models.TextChoices):
        PUBLIC = "public", "Public"
        CONNECTIONS = "connections", "Friends"
        PRIVATE = "private", "Private"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="privacy_setting",
    )
    visibility = models.CharField(
        max_length=15,
        choices=VisibilityModel.Visibility,
        default=VisibilityModel.Visibility.PUBLIC,
    )
    allow_messages = models.BooleanField(default=True)
    show_online_status = models.BooleanField(default=True)
    allow_health_data_sharing = models.BooleanField(default=False)
    public_achievement_sharing = models.BooleanField(default=True)
    data_sharing_categories = models.JSONField(
        default=dict,
        blank=True,
        help_text="Per-category sharing controls.",
    )
    content_visibility_categories = models.JSONField(default=dict, blank=True)
    hidden_profile_sections = models.JSONField(default=list, blank=True)
    training_data_visibility = models.CharField(
        max_length=15,
        choices=VisibilityModel.Visibility,
        default=VisibilityModel.Visibility.PRIVATE,
    )
    location_sharing = models.CharField(
        max_length=15,
        choices=LocationSharing,
        default=LocationSharing.APPROXIMATE,
    )

    class Meta:
        verbose_name = "privacy setting"
        verbose_name_plural = "privacy settings"

    def __str__(self):
        return f"PrivacySetting for {self.user}"
