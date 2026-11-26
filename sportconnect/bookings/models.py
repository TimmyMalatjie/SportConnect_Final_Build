from django.conf import settings
from django.db.models import Q
from django.db import models
from django.urls import reverse
from django.utils import timezone

from core.models import TimeStampedModel


class BookingQuerySet(models.QuerySet):
    def upcoming(self):
        return self.filter(
            starts_at__gte=timezone.now(), status=Booking.Status.CONFIRMED
        )

    def for_owner(self, user):
        return self.filter(owner=user)

    def for_participant(self, user):
        return self.filter(Q(owner=user) | Q(service__owner=user)).distinct()

    def for_provider(self, user):
        return self.filter(service__owner=user)


class Service(TimeStampedModel):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="services"
    )
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    duration_minutes = models.PositiveIntegerField(default=60)
    rate_amount = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True
    )
    rate_currency_code = models.CharField(max_length=3, default="ZAR", blank=True)
    cancellation_fee_percent = models.PositiveSmallIntegerField(
        default=0, help_text="Percent of the paid amount charged on late cancellation (0-100)."
    )
    cancellation_free_hours = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Cancellations made more than this many hours before the start are free. Blank = fee always applies.",
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Booking(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        CONFIRMED = "confirmed", "Confirmed"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"
        NO_SHOW = "no_show", "No Show"

    class SessionMode(models.TextChoices):
        IN_PERSON = "in_person", "In Person"
        ONLINE = "online", "Online"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="bookings"
    )
    service = models.ForeignKey(
        Service, on_delete=models.PROTECT, related_name="bookings"
    )
    payment = models.ForeignKey(
        "payments.Payment",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="bookings",
    )
    package_purchase = models.ForeignKey(
        "PackagePurchase",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="bookings",
    )
    starts_at = models.DateTimeField()
    status = models.CharField(max_length=10, choices=Status, default=Status.PENDING)
    session_mode = models.CharField(
        max_length=10, choices=SessionMode, default=SessionMode.IN_PERSON
    )
    notes = models.TextField(blank=True)
    cancellation_reason = models.TextField(blank=True)
    cancellation_fee_amount = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True
    )
    reminder_sent_at = models.DateTimeField(null=True, blank=True)

    objects = BookingQuerySet.as_manager()

    class Meta:
        ordering = ["starts_at"]

    def __str__(self):
        return f"{self.owner} – {self.service} at {self.starts_at:%Y-%m-%d %H:%M}"

    def get_absolute_url(self):
        return reverse("bookings:booking_detail", kwargs={"pk": self.pk})


class ServicePackage(TimeStampedModel):
    service = models.ForeignKey(
        Service, on_delete=models.CASCADE, related_name="packages"
    )
    name = models.CharField(max_length=150)
    session_count = models.PositiveIntegerField(default=1)
    price_amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency_code = models.CharField(max_length=3, default="ZAR", blank=True)
    validity_days = models.PositiveIntegerField(default=90)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["price_amount"]

    def __str__(self):
        return f"{self.service} - {self.name}"


class PackagePurchase(TimeStampedModel):
    """A user's paid purchase of a ServicePackage with sessions remaining."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="package_purchases",
    )
    package = models.ForeignKey(
        ServicePackage, on_delete=models.PROTECT,
        related_name="purchases",
    )
    payment = models.ForeignKey(
        "payments.Payment",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="package_purchases",
    )
    sessions_remaining = models.PositiveIntegerField(default=0)
    expires_on = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    @property
    def is_usable(self):
        from django.utils import timezone as tz
        return (
            self.sessions_remaining > 0
            and (self.expires_on is None or self.expires_on >= tz.localdate())
        )

    def __str__(self):
        return f"{self.user} – {self.package} ({self.sessions_remaining} left)"


class AvailabilityRule(TimeStampedModel):
    class Weekday(models.IntegerChoices):
        MONDAY = 0, "Monday"
        TUESDAY = 1, "Tuesday"
        WEDNESDAY = 2, "Wednesday"
        THURSDAY = 3, "Thursday"
        FRIDAY = 4, "Friday"
        SATURDAY = 5, "Saturday"
        SUNDAY = 6, "Sunday"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="availability_rules",
    )
    weekday = models.PositiveSmallIntegerField(choices=Weekday.choices)
    start_time = models.TimeField()
    end_time = models.TimeField()

    class Meta:
        ordering = ["weekday", "start_time"]

    def __str__(self):
        return f"{self.owner} {self.get_weekday_display()} {self.start_time}-{self.end_time}"


class AvailabilityException(TimeStampedModel):
    class Kind(models.TextChoices):
        BLOCKED = "blocked", "Blocked"
        EXTRA = "extra", "Extra availability"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="availability_exceptions",
    )
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.BLOCKED)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    reason = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["starts_at"]

    def __str__(self):
        return f"{self.owner} {self.kind} {self.starts_at:%Y-%m-%d}"
