"""
Locations selectors module.

Read queries for Province, City, Suburb, Venue, and related location models.
"""

from typing import List, Optional

from django.conf import settings
from django.db.models import QuerySet, Count, Q, Avg, DecimalField

from accounts.models import User
from locations.models import (
    Province, City, Suburb, Venue, VenueCheckIn,
    Route, SafetyRating, WeatherSnapshot
)


# Province queries
def get_province(pk: int) -> Optional[Province]:
    """
    Get a single province by primary key.
    
    Args:
        pk: The primary key of the province
    
    Returns:
        Province instance or None if not found
    """
    try:
        return Province.objects.get(pk=pk)
    except Province.DoesNotExist:
        return None


def get_province_by_slug(slug: str) -> Optional[Province]:
    """
    Get a single province by slug.
    
    Args:
        slug: The slug of the province
    
    Returns:
        Province instance or None if not found
    """
    try:
        return Province.objects.get(slug=slug)
    except Province.DoesNotExist:
        return None


def list_provinces() -> QuerySet:
    """
    List all provinces ordered by name.
    
    Returns:
        QuerySet of Province instances
    """
    return Province.objects.all().order_by("name")


# City queries
def get_city(pk: int) -> Optional[City]:
    """
    Get a single city by primary key.
    
    Args:
        pk: The primary key of the city
    
    Returns:
        City instance or None if not found
    """
    try:
        return City.objects.get(pk=pk)
    except City.DoesNotExist:
        return None


def list_cities(province: Optional[Province] = None) -> QuerySet:
    """
    List cities, optionally filtered by province.
    
    Args:
        province: Optional province to filter by
    
    Returns:
        QuerySet of City instances
    """
    qs = City.objects.all().order_by("name")
    if province:
        qs = qs.filter(province=province)
    return qs


def list_cities_for_province(province: Province) -> QuerySet:
    """
    List all cities in a province.
    
    Args:
        province: The province
    
    Returns:
        QuerySet of City instances in the province
    """
    return City.objects.filter(province=province).order_by("name")


# Suburb queries
def get_suburb(pk: int) -> Optional[Suburb]:
    """
    Get a single suburb by primary key.
    
    Args:
        pk: The primary key of the suburb
    
    Returns:
        Suburb instance or None if not found
    """
    try:
        return Suburb.objects.get(pk=pk)
    except Suburb.DoesNotExist:
        return None


def list_suburbs(city: Optional[City] = None) -> QuerySet:
    """
    List suburbs, optionally filtered by city.
    
    Args:
        city: Optional city to filter by
    
    Returns:
        QuerySet of Suburb instances
    """
    qs = Suburb.objects.all().order_by("name")
    if city:
        qs = qs.filter(city=city)
    return qs


def list_suburbs_for_city(city: City) -> QuerySet:
    """
    List all suburbs in a city.
    
    Args:
        city: The city
    
    Returns:
        QuerySet of Suburb instances in the city
    """
    return Suburb.objects.filter(city=city).order_by("name")


# Venue queries
def get_venue(pk: int) -> Optional[Venue]:
    """
    Get a single venue by primary key.
    
    Args:
        pk: The primary key of the venue
    
    Returns:
        Venue instance or None if not found
    """
    try:
        return Venue.objects.get(pk=pk)
    except Venue.DoesNotExist:
        return None


def get_venue_by_slug(slug: str) -> Optional[Venue]:
    """
    Get a single venue by slug.
    
    Args:
        slug: The slug of the venue
    
    Returns:
        Venue instance or None if not found
    """
    try:
        return Venue.objects.get(slug=slug)
    except Venue.DoesNotExist:
        return None


def list_venues(suburb: Optional[Suburb] = None) -> QuerySet:
    """
    List venues, optionally filtered by suburb.
    
    Args:
        suburb: Optional suburb to filter by
    
    Returns:
        QuerySet of Venue instances
    """
    qs = Venue.objects.all().order_by("name")
    if suburb:
        qs = qs.filter(suburb=suburb)
    return qs


def list_venues_for_suburb(suburb: Suburb) -> QuerySet:
    """
    List all venues in a suburb.
    
    Args:
        suburb: The suburb
    
    Returns:
        QuerySet of Venue instances in the suburb
    """
    return Venue.objects.filter(suburb=suburb).order_by("name")


def list_venues_with_checkin_count() -> QuerySet:
    """
    List all venues with count of check-ins.
    
    Returns:
        QuerySet of Venue instances annotated with checkin_count
    """
    return Venue.objects.annotate(
        checkin_count=Count("checkins", distinct=True)
    ).order_by("-checkin_count", "name")


def search_venues(query: str) -> QuerySet:
    """
    Search for venues by name or address.
    
    Args:
        query: Search query string
    
    Returns:
        QuerySet of matching Venue instances
    """
    return Venue.objects.filter(
        Q(name__icontains=query) | Q(address__icontains=query)
    ).order_by("name")


# VenueCheckIn queries
def get_venue_checkin(pk: int) -> Optional[VenueCheckIn]:
    """
    Get a single venue check-in by primary key.
    
    Args:
        pk: The primary key of the check-in
    
    Returns:
        VenueCheckIn instance or None if not found
    """
    try:
        return VenueCheckIn.objects.get(pk=pk)
    except VenueCheckIn.DoesNotExist:
        return None


def list_venue_checkins_for_user(user: User) -> QuerySet:
    """
    List all venue check-ins for a user.
    
    Args:
        user: The user
    
    Returns:
        QuerySet of VenueCheckIn instances
    """
    return VenueCheckIn.objects.filter(user=user).select_related(
        "venue"
    ).order_by("-created_at")


def list_venue_checkins_for_venue(venue: Venue) -> QuerySet:
    """
    List all check-ins at a specific venue.
    
    Args:
        venue: The venue
    
    Returns:
        QuerySet of VenueCheckIn instances
    """
    return VenueCheckIn.objects.filter(venue=venue).select_related(
        "user"
    ).order_by("-created_at")


def count_venue_checkins(venue: Venue) -> int:
    """
    Count total check-ins at a venue.
    
    Args:
        venue: The venue
    
    Returns:
        Count of check-ins
    """
    return VenueCheckIn.objects.filter(venue=venue).count()


# Route queries
def get_route(pk: int) -> Optional[Route]:
    """
    Get a single route by primary key.
    
    Args:
        pk: The primary key of the route
    
    Returns:
        Route instance or None if not found
    """
    try:
        return Route.objects.get(pk=pk)
    except Route.DoesNotExist:
        return None


def get_route_by_slug(slug: str) -> Optional[Route]:
    """
    Get a single route by slug.
    
    Args:
        slug: The slug of the route
    
    Returns:
        Route instance or None if not found
    """
    try:
        return Route.objects.get(slug=slug)
    except Route.DoesNotExist:
        return None


def list_routes_for_user(user: User) -> QuerySet:
    """
    List all routes created by a user.
    
    Args:
        user: The owner of the routes
    
    Returns:
        QuerySet of Route instances
    """
    return Route.objects.filter(owner=user).order_by("name")


def list_all_routes() -> QuerySet:
    """
    List all routes ordered by name.
    
    Returns:
        QuerySet of Route instances
    """
    return Route.objects.all().order_by("name")


def search_routes(query: str) -> QuerySet:
    """
    Search for routes by name or description.
    
    Args:
        query: Search query string
    
    Returns:
        QuerySet of matching Route instances
    """
    return Route.objects.filter(
        Q(name__icontains=query) | Q(description__icontains=query)
    ).order_by("name")


# SafetyRating queries
def _target_content_type(target):
    from django.contrib.contenttypes.models import ContentType

    return ContentType.objects.get_for_model(target)


def get_safety_rating(pk: int) -> Optional[SafetyRating]:
    """
    Get a single safety rating by primary key.

    Args:
        pk: The primary key of the rating

    Returns:
        SafetyRating instance or None if not found
    """
    try:
        return SafetyRating.objects.get(pk=pk)
    except SafetyRating.DoesNotExist:
        return None


def list_safety_ratings_for_target(target) -> QuerySet:
    """
    List all safety ratings for a Suburb or Route target.

    Args:
        target: The Suburb or Route instance

    Returns:
        QuerySet of SafetyRating instances
    """
    return SafetyRating.objects.filter(
        content_type=_target_content_type(target),
        object_id=target.pk,
    ).select_related("user").order_by("-created_at")


def get_target_average_safety_rating(target) -> Optional[float]:
    """
    Get the average safety rating for a target.

    Args:
        target: The Suburb or Route instance

    Returns:
        Average rating (1-5) or None if no ratings
    """
    result = list_safety_ratings_for_target(target).aggregate(
        avg_rating=Avg("rating", output_field=DecimalField())
    )
    return float(result["avg_rating"]) if result["avg_rating"] else None


def count_safety_ratings(target) -> int:
    """
    Count safety ratings for a target.

    Args:
        target: The Suburb or Route instance

    Returns:
        Count of ratings
    """
    return list_safety_ratings_for_target(target).count()


def get_route_safety_rating(pk: int) -> Optional[SafetyRating]:
    """Backwards-compatible alias."""
    return get_safety_rating(pk)


def list_route_safety_ratings_for_route(route: Route) -> QuerySet:
    """Backwards-compatible alias."""
    return list_safety_ratings_for_target(route)


def get_route_average_safety_rating(route: Route) -> Optional[float]:
    """Backwards-compatible alias."""
    return get_target_average_safety_rating(route)


def count_route_safety_ratings(route: Route) -> int:
    """Backwards-compatible alias."""
    return count_safety_ratings(route)


# WeatherSnapshot queries
def get_weather_snapshot(pk: int) -> Optional[WeatherSnapshot]:
    """
    Get a single weather snapshot by primary key.
    
    Args:
        pk: The primary key of the snapshot
    
    Returns:
        WeatherSnapshot instance or None if not found
    """
    try:
        return WeatherSnapshot.objects.get(pk=pk)
    except WeatherSnapshot.DoesNotExist:
        return None


def list_weather_snapshots_for_venue(venue: Venue) -> QuerySet:
    """
    List all weather snapshots for a venue.
    
    Args:
        venue: The venue
    
    Returns:
        QuerySet of WeatherSnapshot instances
    """
    return WeatherSnapshot.objects.filter(venue=venue).order_by("-recorded_at")


def get_latest_weather_snapshot(venue: Venue) -> Optional[WeatherSnapshot]:
    """
    Get the most recent weather snapshot for a venue.
    
    Args:
        venue: The venue
    
    Returns:
        WeatherSnapshot instance or None if not found
    """
    return WeatherSnapshot.objects.filter(
        venue=venue
    ).order_by("-recorded_at").first()


def list_recent_weather_snapshots(limit: int = 10) -> QuerySet:
    """
    List recent weather snapshots across all venues.
    
    Args:
        limit: Maximum number of snapshots to return
    
    Returns:
        QuerySet of WeatherSnapshot instances
    """
    return WeatherSnapshot.objects.all().order_by("-recorded_at")[:limit]
