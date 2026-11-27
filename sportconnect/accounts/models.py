import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone

from core.fields import EncryptedTextField

from core.models import TimeStampedModel

from .managers import UserManager


class User(AbstractUser):
    objects = UserManager()
    class SignupRole(models.TextChoices):
        ATHLETE = "athlete", "Athlete"
        ENTHUSIAST = "enthusiast", "Enthusiast"
        COACH = "coach", "Coach"
        PHYSIO = "physio", "Physiotherapist"
        NUTRITIONIST = "nutritionist", "Nutritionist"
        TEAM_MANAGER = "team_manager", "Team Manager"
        ORGANIZATION_ADMIN = "organization_admin", "Organization Admin"
        EVENT_ORGANIZER = "event_organizer", "Event Organizer"
        MODERATOR = "moderator", "Moderator"
        PLATFORM_ADMIN = "platform_admin", "Platform Admin"

    signup_role = models.CharField(
        max_length=20, choices=SignupRole, default=SignupRole.ATHLETE
    )
    is_email_verified = models.BooleanField(default=False)
    is_locked = models.BooleanField(default=False)
    deleted_at = models.DateTimeField(null=True, blank=True)
    onboarding_completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["username"]

    def __str__(self):
        return self.username

    @property
    def display_name(self):
        return self.get_full_name() or self.username

    @property
    def roles(self):
        """All role names this user holds: Django Groups plus signup_role."""
        names = set(self.groups.values_list("name", flat=True))
        if self.signup_role:
            names.add(self.signup_role)
        return names

    def has_role(self, *names):
        """True when the user holds any of the given role names."""
        if not self.is_authenticated:
            return False
        return bool(self.roles & set(names))


class EmailVerificationToken(TimeStampedModel):
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="email_verification_tokens"
    )
    email = models.EmailField()
    token = models.CharField(max_length=64, unique=True, default="")
    expires_at = models.DateTimeField()

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.token:
            self.token = secrets.token_urlsafe(32)
        if not self.expires_at:
            self.expires_at = timezone.now() + timedelta(hours=24)
        super().save(*args, **kwargs)

    def is_valid(self):
        return timezone.now() < self.expires_at

    def __str__(self):
        return f"EmailVerificationToken for {self.email}"


class PhoneVerificationCode(TimeStampedModel):
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="phone_verification_codes"
    )
    phone = models.CharField(max_length=20)
    code = models.CharField(max_length=6)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    verified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def is_valid(self):
        return timezone.now() < self.expires_at

    def __str__(self):
        return f"PhoneVerificationCode for {self.phone}"


class TwoFactorDevice(TimeStampedModel):
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="two_factor_devices"
    )
    name = models.CharField(max_length=100)
    secret = EncryptedTextField()
    is_confirmed = models.BooleanField(default=False)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.user})"


class SocialLoginLink(TimeStampedModel):
    class Provider(models.TextChoices):
        GOOGLE = "google", "Google"
        APPLE = "apple", "Apple"
        FACEBOOK = "facebook", "Facebook"

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="social_login_links"
    )
    provider = models.CharField(max_length=30, choices=Provider)
    provider_user_id = models.CharField(max_length=255)
    email = models.EmailField(blank=True)

    class Meta:
        ordering = ["provider"]
        constraints = [
            models.UniqueConstraint(
                fields=["provider", "provider_user_id"],
                name="uniq_socialloginlink_provider_uid",
            )
        ]

    def __str__(self):
        return f"{self.provider}:{self.provider_user_id} -> {self.user}"
