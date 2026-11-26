from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils.text import slugify
from core.models import TimeStampedModel, VisibilityModel
from recruitment.managers import RecruitmentPostManager


class RecruitmentPost(TimeStampedModel, VisibilityModel):
    objects = RecruitmentPostManager()

    class PostKind(models.TextChoices):
        TRYOUT = "tryout", "Tryout"
        PLAYER_WANTED = "player_wanted", "Player wanted"
        COLLABORATOR = "collaborator", "Collaborator"
        TRAINING_PARTNER = "training_partner", "Training partner"
        VOLUNTEER = "volunteer", "Volunteer"
        AMBASSADOR = "ambassador", "Ambassador"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        ACTIVE = "active", "Active"
        FILLED = "filled", "Filled"
        EXPIRED = "expired", "Expired"

    class ExperienceLevel(models.TextChoices):
        ANY = "any", "Any level"
        ENTRY = "entry", "Entry"
        INTERMEDIATE = "intermediate", "Intermediate"
        ADVANCED = "advanced", "Advanced"
        PROFESSIONAL = "professional", "Professional"

    team = models.ForeignKey(
        "teams.Team", on_delete=models.CASCADE, related_name="recruitment_posts"
    )
    posted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="recruitment_posts",
    )
    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    post_kind = models.CharField(max_length=30, choices=PostKind.choices)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    description = models.TextField(blank=True)
    requirements = models.TextField(blank=True)
    age_min = models.PositiveSmallIntegerField(null=True, blank=True)
    age_max = models.PositiveSmallIntegerField(null=True, blank=True)
    positions = models.CharField(max_length=300, blank=True)
    deadline_on = models.DateField(null=True, blank=True)
    trial_on = models.DateTimeField(null=True, blank=True)
    trial_venue = models.ForeignKey(
        "locations.Venue", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="recruitment_trials",
    )
    required_skills = models.JSONField(default=list, blank=True)
    availability = models.CharField(max_length=150, blank=True)
    experience_level = models.CharField(
        max_length=15,
        choices=ExperienceLevel,
        default=ExperienceLevel.ANY,
    )
    goal_alignment = models.CharField(max_length=300, blank=True)
    personality_fit = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)[:200]
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("recruitment:recruitmentpost_detail", kwargs={"slug": self.slug})

    def __str__(self):
        return self.title


