from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils.text import slugify

from core.models import TimeStampedModel, VisibilityModel
from music.managers import MusicChallengeManager, MusicPlaylistManager


class MusicAccountLink(TimeStampedModel):
    class Platform(models.TextChoices):
        SPOTIFY = "spotify", "Spotify"
        APPLE_MUSIC = "apple_music", "Apple Music"
        YOUTUBE_MUSIC = "youtube_music", "YouTube Music"
        DEEZER = "deezer", "Deezer"
        TIDAL = "tidal", "Tidal"
        SOUNDCLOUD = "soundcloud", "SoundCloud"
        AUDIOMACK = "audiomack", "Audiomack"
        BOOMPLAY = "boomplay", "Boomplay"
        ANGHAMI = "anghami", "Anghami"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="music_links"
    )
    platform = models.CharField(max_length=20, choices=Platform.choices)
    external_account_id = models.CharField(max_length=200)
    display_name = models.CharField(max_length=200, blank=True)
    is_active = models.BooleanField(default=True)
    linked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["platform"]
        constraints = [
            models.UniqueConstraint(fields=["user", "platform"], name="uniq_music_link_user_platform")
        ]

    def __str__(self):
        return f"{self.user} - {self.platform}"


class MusicPlaylist(TimeStampedModel, VisibilityModel):
    objects = MusicPlaylistManager()

    class Category(models.TextChoices):
        PRE_WORKOUT = "pre_workout", "Pre-workout pump-up"
        RUNNING = "running", "Running"
        COOLDOWN_RECOVERY = "cooldown_recovery", "Cool-down and recovery"
        YOGA_MEDITATION = "yoga_meditation", "Yoga and meditation"
        SPORTS_ANTHEMS = "sports_anthems", "Sports anthems and motivation"
        OTHER = "other", "Other"

    class Genre(models.TextChoices):
        AMAPIANO = "amapiano", "Amapiano"
        AFROBEAT = "afrobeat", "Afrobeat"
        HOUSE = "house", "House"
        GOSPEL = "gospel", "Gospel"
        POP = "pop", "Pop"
        HIP_HOP = "hip_hop", "Hip hop"
        JAZZ = "jazz", "Jazz"
        ROCK = "rock", "Rock"
        OTHER = "other", "Other"

    class Mood(models.TextChoices):
        ENERGETIC = "energetic", "Energetic"
        CHILL = "chill", "Chill"
        FOCUS = "focus", "Focus"
        PUMP_UP = "pump_up", "Pump up"
        RECOVERY = "recovery", "Recovery"
        MOTIVATIONAL = "motivational", "Motivational"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="music_playlists"
    )
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    platform = models.CharField(max_length=20, choices=MusicAccountLink.Platform.choices, blank=True)
    external_playlist_id = models.CharField(max_length=200, blank=True)
    external_playlist_url = models.URLField(max_length=500, blank=True)
    artist = models.CharField(max_length=200, blank=True)
    cover_art_url = models.URLField(max_length=500, blank=True)
    category = models.CharField(max_length=30, choices=Category.choices, default=Category.OTHER)
    bpm = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(300)],
    )
    genre = models.CharField(max_length=80, blank=True, choices=Genre)
    mood = models.CharField(max_length=80, blank=True, choices=Mood)
    is_featured = models.BooleanField(default=True)
    followers = models.ManyToManyField(
        settings.AUTH_USER_MODEL, blank=True, related_name="followed_music_playlists"
    )
    collaborators = models.ManyToManyField(
        settings.AUTH_USER_MODEL, blank=True, related_name="collaborating_music_playlists"
    )
    copied_from = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True, related_name="copies"
    )

    @property
    def embed_url(self):
        if not self.external_playlist_url:
            return ""
        from .links import get_music_embed_url

        try:
            return get_music_embed_url(self.external_playlist_url)
        except ValueError:
            return ""

    def __str__(self):
        return self.name


class MusicTrackLink(TimeStampedModel):
    playlist = models.ForeignKey(MusicPlaylist, on_delete=models.CASCADE, related_name="tracks")
    title = models.CharField(max_length=250)
    artist = models.CharField(max_length=200, blank=True)
    external_track_id = models.CharField(max_length=200, blank=True)
    external_url = models.URLField(blank=True)
    position = models.PositiveIntegerField(default=0)
    duration_seconds = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        ordering = ["position"]

    def __str__(self):
        return f"{self.title} - {self.artist}"


class MusicChallenge(TimeStampedModel, VisibilityModel):
    objects = MusicChallengeManager()

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        ACTIVE = "active", "Active"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    class Cadence(models.TextChoices):
        ONE_OFF = "one_off", "One-off"
        WEEKLY = "weekly", "Weekly"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="music_challenges"
    )
    community = models.ForeignKey(
        "communities.Community",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="music_challenges",
    )
    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.DRAFT)
    starts_on = models.DateField(null=True, blank=True)
    ends_on = models.DateField(null=True, blank=True)
    target_count = models.PositiveIntegerField(default=0)
    cadence = models.CharField(max_length=10, choices=Cadence.choices, default=Cadence.ONE_OFF)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)[:200]
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title


class MusicChallengeEntry(TimeStampedModel):
    challenge = models.ForeignKey(MusicChallenge, on_delete=models.CASCADE, related_name="entries")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="music_challenge_entries"
    )
    track = models.ForeignKey(
        MusicTrackLink, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="challenge_entries",
    )
    submitted_url = models.URLField(blank=True)
    submitted_on = models.DateField(null=True, blank=True)

    class Meta:
        verbose_name_plural = "Music Challenge Entries"
        constraints = [models.UniqueConstraint(fields=["challenge", "user"], name="uniq_music_entry")]
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user} in {self.challenge}"
