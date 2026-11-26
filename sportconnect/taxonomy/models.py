from django.db import models
from django.db.models import Q
from django.urls import reverse
from django.utils.text import slugify

from core.models import TimeStampedModel


class Sport(TimeStampedModel):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=100, unique=True, blank=True)
    description = models.TextField(blank=True)
    is_adaptive = models.BooleanField(
        default=False,
        help_text="Adaptive or PARA sport (e.g. wheelchair rugby, blind football).",
    )

    class Meta:
        ordering = ["name"]
        verbose_name = "sport"

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("taxonomy:sport_detail", kwargs={"pk": self.pk})


class Interest(TimeStampedModel):
    class Category(models.TextChoices):
        SPORT = "sport", "Sport"
        FITNESS_GOAL = "fitness_goal", "Fitness goal"
        TRAINING_METHOD = "training_method", "Training method"
        DIETARY_PREFERENCE = "dietary_preference", "Dietary preference"
        SPECIAL_INTEREST = "special_interest", "Special interest"

    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=100, unique=True, blank=True)
    category = models.CharField(
        max_length=24,
        choices=Category.choices,
        default=Category.SPECIAL_INTEREST,
    )
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "interest"

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("taxonomy:interest_detail", kwargs={"pk": self.pk})


class UserInterest(TimeStampedModel):
    user = models.ForeignKey(
        "accounts.User", on_delete=models.CASCADE, related_name="user_interests"
    )
    interest = models.ForeignKey(
        Interest, on_delete=models.CASCADE, related_name="user_interests"
    )
    sport = models.ForeignKey(
        Sport, on_delete=models.CASCADE, null=True, blank=True,
        related_name="user_sports",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "interest", "sport"],
                condition=Q(sport__isnull=False),
                name="uniq_userinterest_with_sport",
            ),
            models.UniqueConstraint(
                fields=["user", "interest"],
                condition=Q(sport__isnull=True),
                name="uniq_userinterest_without_sport",
            )
        ]

    def __str__(self):
        return f"{self.user} – {self.interest}"


class Hashtag(TimeStampedModel):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=100, unique=True, blank=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "hashtag"

    def __str__(self):
        return f"#{self.name}"

    def get_absolute_url(self):
        return reverse("taxonomy:hashtag_detail", kwargs={"pk": self.pk})

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)
