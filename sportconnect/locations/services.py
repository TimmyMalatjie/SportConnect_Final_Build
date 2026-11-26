"""
Locations services module.

Business logic and write operations for location models.
"""

from typing import Optional, Dict, Any

import logging

from django.db import transaction

from accounts.models import User
from locations.models import (
    Province, City, Suburb, Venue, VenueCheckIn,
    Route, SafetyRating, WeatherSnapshot
)

logger = logging.getLogger("sportconnect.locations")


# Province services
def create_province(name: str) -> Province:
    """
    Create a new province.
    
    Args:
        name: The province name
    
    Returns:
        The created Province instance
    """
    province = Province.objects.create(name=name)
    return province


def update_province(province: Province, data: Dict[str, Any]) -> Province:
    """
    Update a province with validation.
    
    Args:
        province: The province to update
        data: Dictionary of field updates
    
    Returns:
        The updated Province instance
    """
    for key, value in data.items():
        if hasattr(province, key):
            setattr(province, key, value)
    province.save()
    return province


# City services
def create_city(name: str, province: Province) -> City:
    """
    Create a new city.
    
    Args:
        name: The city name
        province: The province
    
    Returns:
        The created City instance
    """
    city = City.objects.create(name=name, province=province)
    return city


def update_city(city: City, data: Dict[str, Any]) -> City:
    """
    Update a city with validation.
    
    Args:
        city: The city to update
        data: Dictionary of field updates
    
    Returns:
        The updated City instance
    """
    for key, value in data.items():
        if hasattr(city, key):
            setattr(city, key, value)
    city.save()
    return city


# Suburb services
def create_suburb(name: str, city: City) -> Suburb:
    """
    Create a new suburb.
    
    Args:
        name: The suburb name
        city: The city
    
    Returns:
        The created Suburb instance
    """
    suburb = Suburb.objects.create(name=name, city=city)
    return suburb


def update_suburb(suburb: Suburb, data: Dict[str, Any]) -> Suburb:
    """
    Update a suburb with validation.
    
    Args:
        suburb: The suburb to update
        data: Dictionary of field updates
    
    Returns:
        The updated Suburb instance
    """
    for key, value in data.items():
        if hasattr(suburb, key):
            setattr(suburb, key, value)
    suburb.save()
    return suburb


# Venue services
def create_venue(name: str, suburb: Suburb, address: str = "", **kwargs) -> Venue:
    """
    Create a new venue.
    
    Args:
        name: The venue name
        suburb: The suburb
        address: Street address (optional)
        **kwargs: Additional venue fields (latitude, longitude, place_name)
    
    Returns:
        The created Venue instance
    """
    venue = Venue.objects.create(
        name=name,
        suburb=suburb,
        address=address,
        **kwargs
    )
    return venue


def update_venue(venue: Venue, data: Dict[str, Any]) -> Venue:
    """
    Update a venue with validation.
    
    Args:
        venue: The venue to update
        data: Dictionary of field updates
    
    Returns:
        The updated Venue instance
    """
    for key, value in data.items():
        if hasattr(venue, key):
            setattr(venue, key, value)
    venue.save()
    return venue


# VenueCheckIn services
def create_venue_checkin(user: User, venue: Venue) -> VenueCheckIn:
    """
    Create a new venue check-in.
    
    Args:
        user: The user checking in
        venue: The venue being checked into
    
    Returns:
        The created VenueCheckIn instance
    """
    checkin = VenueCheckIn.objects.create(user=user, venue=venue)
    return checkin


def delete_venue_checkin(checkin: VenueCheckIn) -> None:
    """
    Delete a venue check-in.
    
    Args:
        checkin: The check-in to delete
    """
    checkin.delete()


# Route services
def create_route(name: str, owner: User, description: str = "", **kwargs) -> Route:
    """
    Create a new route.
    
    Args:
        name: The route name
        owner: The user creating the route
        description: Route description (optional)
        **kwargs: Additional route fields (latitude, longitude, place_name, distance_km)
    
    Returns:
        The created Route instance
    """
    route = Route.objects.create(
        name=name,
        owner=owner,
        description=description,
        **kwargs
    )
    return route


def update_route(route: Route, data: Dict[str, Any]) -> Route:
    """
    Update a route with validation.
    
    Args:
        route: The route to update
        data: Dictionary of field updates
    
    Returns:
        The updated Route instance
    """
    for key, value in data.items():
        if hasattr(route, key):
            setattr(route, key, value)
    route.save()
    return route


@transaction.atomic
def delete_route(route: Route) -> None:
    """
    Delete a route and all related data.

    Args:
        route: The route to delete
    """
    from django.contrib.contenttypes.models import ContentType

    SafetyRating.objects.filter(
        content_type=ContentType.objects.get_for_model(Route),
        object_id=route.pk,
    ).delete()
    route.delete()


# SafetyRating services
def upsert_safety_rating(
    target,
    user: User,
    rating: int,
    comment: str = ""
) -> SafetyRating:
    """
    Create or update a safety rating for a Suburb or Route target.

    Args:
        target: The Suburb or Route being rated
        user: The user providing the rating
        rating: Rating from 1-5
        comment: Optional comment (default: empty)

    Returns:
        The created or updated SafetyRating instance
    """
    from django.contrib.contenttypes.models import ContentType

    rating_obj, created = SafetyRating.objects.update_or_create(
        content_type=ContentType.objects.get_for_model(target),
        object_id=target.pk,
        user=user,
        defaults={"rating": rating, "comment": comment}
    )
    return rating_obj


def create_route_safety_rating(
    route: Route,
    user: User,
    rating: int,
    comment: str = ""
) -> SafetyRating:
    """Backwards-compatible wrapper for route ratings."""
    return upsert_safety_rating(route, user, rating, comment)


def update_safety_rating(
    rating_obj: SafetyRating,
    data: Dict[str, Any]
) -> SafetyRating:
    """
    Update a safety rating.

    Args:
        rating_obj: The rating to update
        data: Dictionary of field updates

    Returns:
        The updated SafetyRating instance
    """
    for key, value in data.items():
        if hasattr(rating_obj, key):
            setattr(rating_obj, key, value)
    rating_obj.save()
    return rating_obj


def delete_safety_rating(rating: SafetyRating) -> None:
    """
    Delete a safety rating.

    Args:
        rating: The rating to delete
    """
    rating.delete()


def delete_route_safety_rating(rating: SafetyRating) -> None:
    """Backwards-compatible alias."""
    delete_safety_rating(rating)


# WeatherSnapshot services
def create_weather_snapshot(
    temperature_c: float,
    condition: str,
    venue: Optional[Venue] = None,
    latitude: Optional[float] = None,
    longitude: Optional[float] = None,
    place_name: str = "",
    alerts: Optional[list] = None,
    provider: str = "",
    **kwargs
) -> WeatherSnapshot:
    """
    Create a new weather snapshot.

    Args:
        temperature_c: Temperature in Celsius
        condition: Weather condition description
        venue: Optional venue (default: None)
        latitude: Optional latitude coordinate
        longitude: Optional longitude coordinate
        place_name: Optional place name
        alerts: Optional list of weather alert dicts
        provider: Name of the weather provider that supplied the data
        **kwargs: Additional fields

    Returns:
        The created WeatherSnapshot instance
    """
    snapshot = WeatherSnapshot.objects.create(
        temperature_c=temperature_c,
        condition=condition,
        venue=venue,
        latitude=latitude,
        longitude=longitude,
        place_name=place_name,
        alerts=alerts or [],
        provider=provider,
        **kwargs
    )
    return snapshot


def sync_weather_snapshots(max_age_minutes: int = 30) -> int:
    """
    Refresh WeatherSnapshot rows for every venue with coordinates.

    Venues whose latest snapshot is younger than ``max_age_minutes`` are
    skipped. Each venue is fetched independently so one provider failure
    does not abort the run.

    Returns:
        Number of snapshots created.
    """
    from datetime import timedelta

    from django.utils import timezone

    from .providers import get_weather_provider

    cutoff = timezone.now() - timedelta(minutes=max_age_minutes)
    venues = Venue.objects.exclude(latitude__isnull=True).exclude(
        longitude__isnull=True
    )
    provider = get_weather_provider()
    created = 0
    for venue in venues.iterator():
        latest = venue.weather_snapshots.order_by("-recorded_at").first()
        if latest is not None and latest.recorded_at >= cutoff:
            continue
        try:
            data = provider.fetch_current(
                float(venue.latitude), float(venue.longitude)
            )
        except Exception:
            logger.exception(
                "Weather sync failed for venue %s", venue.pk
            )
            continue
        if data.get("temperature_c") is None:
            continue
        create_weather_snapshot(
            temperature_c=data["temperature_c"],
            condition=data.get("condition") or "Conditions updated",
            venue=venue,
            latitude=float(venue.latitude),
            longitude=float(venue.longitude),
            place_name=venue.place_name or venue.name,
            alerts=data.get("alerts") or [],
            provider=data.get("provider") or provider.name,
        )
        created += 1
    return created


def update_weather_snapshot(
    snapshot: WeatherSnapshot,
    data: Dict[str, Any]
) -> WeatherSnapshot:
    """
    Update a weather snapshot.
    
    Args:
        snapshot: The snapshot to update
        data: Dictionary of field updates
    
    Returns:
        The updated WeatherSnapshot instance
    """
    for key, value in data.items():
        if hasattr(snapshot, key):
            setattr(snapshot, key, value)
    snapshot.save()
    return snapshot


def delete_weather_snapshot(snapshot: WeatherSnapshot) -> None:
    """
    Delete a weather snapshot.
    
    Args:
        snapshot: The snapshot to delete
    """
    snapshot.delete()


SEVERE_WEATHER_KEYWORDS = (
    "storm",
    "thunder",
    "heat",
    "heavy rain",
    "wind",
)

SAFETY_ADVISORY_MIN_RATING = 3.0
SAFETY_ADVISORY_DEDUP_HOURS = 12


def send_safety_advisories(within_hours: int = 24) -> int:
    """
    Notify active team members and coaches about hazardous conditions for
    upcoming training sessions at venues.

    A session is flagged when the venue's latest WeatherSnapshot reports a
    severe condition or the venue suburb's average SafetyRating is below
    SAFETY_ADVISORY_MIN_RATING. Recipients are skipped when an identical
    advisory title was already sent within SAFETY_ADVISORY_DEDUP_HOURS.

    Args:
        within_hours: Look-ahead window for session start times (default: 24)

    Returns:
        Number of notifications sent
    """
    from datetime import timedelta

    from django.contrib.contenttypes.models import ContentType
    from django.db.models import Avg
    from django.urls import reverse
    from django.utils import timezone

    from notifications.models import Notification
    from notifications.services import send_notification
    from teams.models import TeamMembership, TeamTrainingSession

    now = timezone.now()
    horizon = now + timedelta(hours=within_hours)
    dedup_since = now - timedelta(hours=SAFETY_ADVISORY_DEDUP_HOURS)
    suburb_ct = ContentType.objects.get_for_model(Suburb)

    sessions = (
        TeamTrainingSession.objects.filter(
            venue__isnull=False,
            starts_at__gte=now,
            starts_at__lte=horizon,
        )
        .select_related("team", "venue__suburb", "coach")
    )

    sent = 0
    for session in sessions:
        venue = session.venue
        reasons = []
        weather = venue.weather_snapshots.order_by("-recorded_at").first()
        if weather is not None:
            condition = (weather.condition or "").lower()
            if any(keyword in condition for keyword in SEVERE_WEATHER_KEYWORDS):
                reasons.append(
                    f"{weather.condition} ({weather.temperature_c}°C)"
                )
        suburb = venue.suburb
        avg_rating = SafetyRating.objects.filter(
            content_type=suburb_ct, object_id=suburb.pk
        ).aggregate(avg=Avg("rating"))["avg"]
        if avg_rating is not None and avg_rating < SAFETY_ADVISORY_MIN_RATING:
            reasons.append(f"area safety rating {avg_rating:.1f}/5")
        if not reasons:
            continue

        title = f"Safety advisory: {session.title}"
        body = f"{venue.name}: " + "; ".join(reasons)
        try:
            url = reverse(
                "teams:session_list", kwargs={"slug": session.team.slug}
            )
        except Exception:
            url = session.team.get_absolute_url()

        member_ids = set(
            TeamMembership.objects.filter(
                team=session.team, status=TeamMembership.Status.ACTIVE
            ).values_list("user_id", flat=True)
        )
        if session.coach_id:
            member_ids.add(session.coach_id)
        recipients = User.objects.filter(pk__in=member_ids)
        for recipient in recipients:
            if Notification.objects.filter(
                recipient=recipient,
                title=title,
                created_at__gte=dedup_since,
            ).exists():
                continue
            send_notification(
                recipient,
                "system",
                title,
                body=body,
                url=url,
                content_object=session,
            )
            sent += 1
    return sent
