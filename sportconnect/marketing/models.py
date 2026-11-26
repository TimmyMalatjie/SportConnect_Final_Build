from django.conf import settings
from django.db import models
from django.utils.text import slugify

from core.models import TimeStampedModel


class Sponsor(TimeStampedModel):
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    website_url = models.URLField(blank=True)
    logo_asset = models.ForeignKey(
        "media.MediaAsset", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="sponsor_logos",
    )
    contact_email = models.EmailField(blank=True)
    is_active = models.BooleanField(default=True)

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)[:200]
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Sponsorship(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACTIVE = "active", "Active"
        ENDED = "ended", "Ended"
        CANCELLED = "cancelled", "Cancelled"

    sponsor = models.ForeignKey(Sponsor, on_delete=models.CASCADE, related_name="sponsorships")
    sponsored_object_type = models.CharField(max_length=50, blank=True)
    sponsored_object_id = models.PositiveBigIntegerField(null=True, blank=True)
    title = models.CharField(max_length=200)
    amount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    currency_code = models.CharField(max_length=3, default="ZAR")
    starts_on = models.DateField(null=True, blank=True)
    ends_on = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.PENDING)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.sponsor} - {self.title}"


class AdPlacement(TimeStampedModel):
    class Kind(models.TextChoices):
        BANNER = "banner", "Banner"
        SPONSORED_POST = "sponsored_post", "Sponsored post"
        FEATURED_LISTING = "featured_listing", "Featured listing"
        EMAIL = "email", "Email"

    class Slot(models.TextChoices):
        FEED_INLINE = "feed_inline", "Feed inline"
        FEED_SIDEBAR = "feed_sidebar", "Feed sidebar"
        EVENT_DETAIL = "event_detail", "Event detail"
        JOB_LISTING = "job_listing", "Job listing"
        COMMUNITY_SIDEBAR = "community_sidebar", "Community sidebar"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACTIVE = "active", "Active"
        PAUSED = "paused", "Paused"
        ENDED = "ended", "Ended"
        REJECTED = "rejected", "Rejected"

    sponsor = models.ForeignKey(Sponsor, on_delete=models.CASCADE, related_name="ad_placements")
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="submitted_ad_placements",
    )
    kind = models.CharField(max_length=20, choices=Kind.choices)
    slot = models.CharField(max_length=20, choices=Slot.choices, default=Slot.FEED_SIDEBAR)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE)
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    target_url = models.URLField(blank=True)
    image_asset = models.ForeignKey(
        "media.MediaAsset", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="ad_images",
    )
    sponsored_object_type = models.CharField(max_length=50, blank=True)
    sponsored_object_id = models.PositiveBigIntegerField(null=True, blank=True)
    target_sports = models.ManyToManyField(
        "taxonomy.Sport", blank=True, related_name="targeted_ad_placements"
    )
    target_interests = models.ManyToManyField(
        "taxonomy.Interest", blank=True, related_name="targeted_ad_placements"
    )
    target_province = models.ForeignKey(
        "locations.Province", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="targeted_ad_placements",
    )
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    impression_count = models.PositiveIntegerField(default=0)
    click_count = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.kind}: {self.title}"


class RevenueShare(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PAID = "paid", "Paid"
        CANCELLED = "cancelled", "Cancelled"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="revenue_shares"
    )
    period_start = models.DateField()
    period_end = models.DateField()
    gross_amount = models.DecimalField(max_digits=12, decimal_places=2)
    rate_percent = models.DecimalField(max_digits=5, decimal_places=2)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency_code = models.CharField(max_length=3, default="ZAR")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    paid_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-period_end", "-created_at"]

    def __str__(self):
        return f"{self.owner} {self.period_start}–{self.period_end}: {self.amount} {self.currency_code}"


class Referral(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        QUALIFIED = "qualified", "Qualified"
        REWARDED = "rewarded", "Rewarded"
        REJECTED = "rejected", "Rejected"

    referrer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="referrals_made"
    )
    referee = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="referral_received", null=True, blank=True,
    )
    referral_code = models.CharField(max_length=50, unique=True)
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.PENDING)
    reward_amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    currency_code = models.CharField(max_length=3, default="ZAR")
    qualified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["referee"],
                condition=models.Q(referee__isnull=False),
                name="uniq_referral_referee",
            )
        ]

    def __str__(self):
        return f"{self.referrer} referred {self.referee_id}"
