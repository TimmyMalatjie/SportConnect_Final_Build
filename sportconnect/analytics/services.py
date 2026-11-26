from datetime import datetime, time, timedelta
from urllib.parse import urlsplit

from django.contrib.contenttypes.models import ContentType
from django.db.models import Sum
from django.utils import timezone

from .models import (
    ContentImpression,
    ConversionEvent,
    DailyMetric,
    ProfileViewEvent,
    TrafficSource,
)


def record_daily_metric(metric_date, metric_name, value, dimensions=None):
    """Upsert a daily aggregate; one row per (date, metric_name)."""
    metric, _ = DailyMetric.objects.update_or_create(
        metric_date=metric_date,
        metric_name=metric_name,
        defaults={"value": value, "dimensions": dimensions or {}},
    )
    return metric


def aggregate_daily_metrics(metric_date=None):
    """Compute and store platform daily metrics for the given date (default: yesterday)."""
    from django.contrib.auth import get_user_model

    from bookings.models import Booking
    from payments.models import Payment
    from posts.models import Post

    if metric_date is None:
        metric_date = timezone.localdate() - timezone.timedelta(days=1)

    User = get_user_model()
    day_start = timezone.make_aware(datetime.combine(metric_date, time.min))
    day_end = day_start + timedelta(days=1)

    metrics = {
        "new_users": User.objects.filter(
            date_joined__gte=day_start, date_joined__lt=day_end
        ).count(),
        "profile_views": ProfileViewEvent.objects.filter(
            created_at__gte=day_start, created_at__lt=day_end
        ).count(),
        "posts_published": Post.objects.filter(
            status=Post.Status.PUBLISHED,
            published_at__gte=day_start,
            published_at__lt=day_end,
        ).count(),
        "bookings_created": Booking.objects.filter(
            created_at__gte=day_start, created_at__lt=day_end
        ).count(),
        "payments_captured": Payment.objects.filter(
            status=Payment.Status.PAID,
            paid_at__gte=day_start,
            paid_at__lt=day_end,
        ).aggregate(total=Sum("amount"))["total"]
        or 0,
    }
    for name, value in metrics.items():
        record_daily_metric(metric_date, name, value)
    return metrics


def classify_traffic_source(referrer="", request_host=""):
    try:
        hostname = (urlsplit(referrer).hostname or "").lower().rstrip(".")
    except ValueError:
        return TrafficSource.REFERRAL
    if not hostname:
        return TrafficSource.DIRECT
    current_host = (request_host or "").split(":", 1)[0].lower().rstrip(".")
    if current_host and (hostname == current_host or hostname.endswith("." + current_host)):
        return TrafficSource.INTERNAL
    def matches_domain(domains):
        return any(
            hostname == domain or hostname.endswith("." + domain)
            for domain in domains
        )

    if matches_domain(
        (
            "google.com",
            "google.co.za",
            "google.co.uk",
            "google.ca",
            "google.com.au",
            "google.de",
            "bing.com",
            "duckduckgo.com",
            "search.yahoo.com",
            "yahoo.com",
            "baidu.com",
            "yandex.com",
            "ecosia.org",
            "search.brave.com",
        )
    ):
        return TrafficSource.SEARCH
    if matches_domain(
        (
            "facebook.com",
            "instagram.com",
            "linkedin.com",
            "tiktok.com",
            "twitter.com",
            "x.com",
            "youtube.com",
            "whatsapp.com",
        )
    ):
        return TrafficSource.SOCIAL
    return TrafficSource.REFERRAL


def record_profile_view(
    profile, viewer=None, session_key="", source=TrafficSource.DIRECT
):
    if profile is None:
        return None
    if viewer is not None and getattr(viewer, "is_authenticated", False):
        if getattr(viewer, "profile", None) == profile:
            return None
        viewer_obj = viewer
    else:
        viewer_obj = None
    return ProfileViewEvent.objects.create(
        viewer=viewer_obj,
        profile=profile,
        session_key=session_key or "",
        source=source,
    )


def record_impression(
    target,
    user=None,
    surface="",
    owner=None,
    team=None,
    source=TrafficSource.DIRECT,
):
    if target is None:
        return None
    owner = (
        owner
        or getattr(target, "author", None)
        or getattr(target, "organizer", None)
        or getattr(target, "manager", None)
    )
    if team is None:
        team = getattr(target, "team", None)
        if team is None and target.__class__._meta.label_lower == "teams.team":
            team = target
    if (
        owner is not None
        and user is not None
        and getattr(user, "is_authenticated", False)
        and owner.pk == user.pk
    ):
        return None
    ct = ContentType.objects.get_for_model(target)
    user_obj = user if getattr(user, "is_authenticated", False) else None
    return ContentImpression.objects.create(
        user=user_obj,
        owner=owner,
        team=team,
        content_type=ct,
        object_id=target.pk,
        surface=surface or "",
        source=source,
    )


def record_conversion(
    user, kind, target=None, value_amount=None, currency_code="ZAR", owner=None
):
    ct = None
    obj_id = None
    if target is not None:
        ct = ContentType.objects.get_for_model(target)
        obj_id = target.pk
        owner = owner or getattr(target, "organizer", None)
        if owner is None:
            owner = getattr(getattr(target, "service", None), "owner", None)
    return ConversionEvent.objects.create(
        user=user if getattr(user, "is_authenticated", False) else None,
        owner=owner,
        kind=kind,
        content_type=ct,
        object_id=obj_id,
        value_amount=value_amount,
        currency_code=currency_code or "ZAR",
    )
