from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils.text import slugify

from core.models import TimeStampedModel, VisibilityModel
from challenges.managers import ChallengeManager


class Challenge(TimeStampedModel, VisibilityModel):
    objects = ChallengeManager()

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        UPCOMING = "upcoming", "Upcoming"
        ACTIVE = "active", "Active"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    class ChallengeType(models.TextChoices):
        DISTANCE = "distance", "Distance"
        CONSISTENCY = "consistency", "Consistency"
        PERFORMANCE = "performance", "Performance"
        TEAM_VS_TEAM = "team_vs_team", "Team vs Team"
        FUNDRAISING = "fundraising", "Fundraising"

    class JoinPolicy(models.TextChoices):
        PUBLIC = "public", "Public"
        REQUEST = "request", "Request to join"
        INVITE_ONLY = "invite_only", "Invite only"

    class GoalUnit(models.TextChoices):
        KILOMETERS = "kilometers", "Kilometers"
        METERS = "meters", "Meters"
        SECONDS = "seconds", "Seconds"
        MINUTES = "minutes", "Minutes"
        WORKOUTS = "workouts", "Workouts"
        SESSIONS = "sessions", "Sessions"
        PERCENT = "percent", "Percent"

    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200, unique=True, blank=True)
    sport = models.ForeignKey(
        "taxonomy.Sport",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="challenges",
    )
    description = models.TextField(blank=True)
    challenge_type = models.CharField(max_length=20, choices=ChallengeType)
    join_policy = models.CharField(
        max_length=15, choices=JoinPolicy, default=JoinPolicy.PUBLIC
    )
    status = models.CharField(
        max_length=10, choices=Status, default=Status.DRAFT
    )
    starts_on = models.DateField(null=True, blank=True)
    ends_on = models.DateField(null=True, blank=True)
    goal_value = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    goal_unit = models.CharField(
        max_length=20, choices=GoalUnit, blank=True
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="owned_challenges",
    )
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="challenges",
    )
    gps_verification_required = models.BooleanField(default=False)
    flexible_completion = models.BooleanField(default=True)
    global_participation = models.BooleanField(default=True)
    local_impact_description = models.TextField(blank=True)
    medal_available = models.BooleanField(default=False)
    swag_available = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("challenges:challenge_detail", kwargs={"slug": self.slug})

    def activate(self):
        if self.status not in (self.Status.DRAFT, self.Status.UPCOMING):
            from challenges.exceptions import ChallengeStateError

            raise ChallengeStateError(
                "Only draft or upcoming challenges can be activated."
            )
        self.status = self.Status.ACTIVE
        self.save(update_fields=["status", "updated_at"])

    def complete(self):
        if self.status != self.Status.ACTIVE:
            from challenges.exceptions import ChallengeStateError

            raise ChallengeStateError(
                "Only active challenges can be marked completed."
            )
        self.status = self.Status.COMPLETED
        self.save(update_fields=["status", "updated_at"])
