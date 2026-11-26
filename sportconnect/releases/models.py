import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.text import slugify

from core.models import TimeStampedModel, VisibilityModel


class ReleaseNote(TimeStampedModel, VisibilityModel):
    """A published platform change visible to users ("What's new")."""

    class Audience(models.TextChoices):
        EVERYONE = "everyone", "Everyone"
        ATHLETES = "athletes", "Athletes & Enthusiasts"
        PROFESSIONALS = "professionals", "Coaches & Professionals"
        STAFF = "staff", "Staff Only"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"
        ARCHIVED = "archived", "Archived"

    slug = models.SlugField(max_length=120, unique=True, blank=True)
    title = models.CharField(max_length=200)
    summary = models.CharField(max_length=300, blank=True)
    body = models.TextField(blank=True)
    version = models.CharField(max_length=40, blank=True)
    audience = models.CharField(
        max_length=20, choices=Audience, default=Audience.EVERYONE
    )
    status = models.CharField(
        max_length=15, choices=Status, default=Status.DRAFT
    )
    published_at = models.DateTimeField(null=True, blank=True)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="release_notes",
    )

    class Meta:
        ordering = ["-published_at", "-created_at"]

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title)[:100] or "release"
            slug = base
            n = 2
            while ReleaseNote.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base}-{n}"
                n += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title

    @property
    def is_new_for(self):
        return self.status == self.Status.PUBLISHED and self.published_at

    def audience_roles(self):
        if self.audience == self.Audience.EVERYONE:
            return None
        if self.audience == self.Audience.STAFF:
            return {"platform_admin", "moderator"}
        if self.audience == self.Audience.ATHLETES:
            return {"athlete", "enthusiast"}
        if self.audience == self.Audience.PROFESSIONALS:
            return {"coach", "physio", "nutritionist"}
        return None


class ReleaseNoteView(TimeStampedModel):
    """Records that a user has seen a release note (drives 'New' badges)."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="release_note_views",
    )
    note = models.ForeignKey(
        ReleaseNote,
        on_delete=models.CASCADE,
        related_name="views",
    )
    viewed_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-viewed_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "note"], name="uniq_releasenoteview_user_note"
            )
        ]

    def __str__(self):
        return f"{self.user} viewed {self.note}"
