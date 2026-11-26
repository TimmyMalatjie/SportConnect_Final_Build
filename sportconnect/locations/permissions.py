"""
Locations permissions module.

Permission checks for Province, City, Suburb, Venue, and related location models.
"""

from django.contrib.auth.mixins import UserPassesTestMixin
from django.core.exceptions import PermissionDenied

from accounts.models import User
from locations.models import (
    Province, City, Suburb, Venue, VenueCheckIn,
    Route, SafetyRating, WeatherSnapshot
)


# Province permissions
def can_view_province(user: object, province: Province) -> bool:
    """
    Check if user can view a province (all provinces are publicly viewable).
    
    Args:
        user: The user attempting to view
        province: The province object
    
    Returns:
        True, as all provinces are public
    """
    return True


def can_edit_province(user: object, province: Province) -> bool:
    """
    Check if user can edit a province (staff only).
    
    Args:
        user: The user attempting to edit
        province: The province object
    
    Returns:
        True if user is staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False
    return user.is_staff


# City permissions
def can_view_city(user: object, city: City) -> bool:
    """
    Check if user can view a city (all cities are publicly viewable).
    
    Args:
        user: The user attempting to view
        city: The city object
    
    Returns:
        True, as all cities are public
    """
    return True


def can_edit_city(user: object, city: City) -> bool:
    """
    Check if user can edit a city (staff only).
    
    Args:
        user: The user attempting to edit
        city: The city object
    
    Returns:
        True if user is staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False
    return user.is_staff


# Suburb permissions
def can_view_suburb(user: object, suburb: Suburb) -> bool:
    """
    Check if user can view a suburb (all suburbs are publicly viewable).
    
    Args:
        user: The user attempting to view
        suburb: The suburb object
    
    Returns:
        True, as all suburbs are public
    """
    return True


def can_edit_suburb(user: object, suburb: Suburb) -> bool:
    """
    Check if user can edit a suburb (staff only).
    
    Args:
        user: The user attempting to edit
        suburb: The suburb object
    
    Returns:
        True if user is staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False
    return user.is_staff


# Venue permissions
def can_view_venue(user: object, venue: Venue) -> bool:
    """
    Check if user can view a venue (all venues are publicly viewable).
    
    Args:
        user: The user attempting to view
        venue: The venue object
    
    Returns:
        True, as all venues are public
    """
    return True


def can_edit_venue(user: object, venue: Venue) -> bool:
    """
    Check if user can edit a venue (staff only).
    
    Args:
        user: The user attempting to edit
        venue: The venue object
    
    Returns:
        True if user is staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False
    return user.is_staff


def can_create_venue(user: object) -> bool:
    """
    Check if user can create a venue (staff only).
    
    Args:
        user: The user attempting to create
    
    Returns:
        True if user is staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False
    return user.is_staff


# VenueCheckIn permissions
def can_create_venue_checkin(user: object) -> bool:
    """
    Check if user can create a venue check-in.
    
    Args:
        user: The user attempting to check in
    
    Returns:
        True if user is authenticated
    """
    if not user or not user.is_authenticated:
        return False
    return True


def can_view_venue_checkin(user: object, checkin: VenueCheckIn) -> bool:
    """
    Check if user can view a venue check-in.
    
    Args:
        user: The user attempting to view
        checkin: The check-in object
    
    Returns:
        True if own check-in or staff
    """
    if not user or not user.is_authenticated:
        return False
    
    if user.is_staff:
        return True
    
    # Users can view their own check-ins
    return user == checkin.user


def can_delete_venue_checkin(user: object, checkin: VenueCheckIn) -> bool:
    """
    Check if user can delete a venue check-in.
    
    Args:
        user: The user attempting to delete
        checkin: The check-in object
    
    Returns:
        True if own check-in or staff
    """
    if not user or not user.is_authenticated:
        return False
    
    if user.is_staff:
        return True
    
    # Only the user who created the check-in can delete it
    return user == checkin.user


# Route permissions
def can_view_route(user: object, route: Route) -> bool:
    """
    Check if user can view a route (all routes are publicly viewable).
    
    Args:
        user: The user attempting to view
        route: The route object
    
    Returns:
        True, as all routes are public
    """
    return True


def can_edit_route(user: object, route: Route) -> bool:
    """
    Check if user can edit a route (must be owner or staff).
    
    Args:
        user: The user attempting to edit
        route: The route object
    
    Returns:
        True if owner or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False
    
    if user.is_staff:
        return True
    
    # Only the owner can edit their route
    return user == route.owner


def can_delete_route(user: object, route: Route) -> bool:
    """
    Check if user can delete a route (must be owner or staff).
    
    Args:
        user: The user attempting to delete
        route: The route object
    
    Returns:
        True if owner or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False
    
    if user.is_staff:
        return True
    
    # Only the owner can delete their route
    return user == route.owner


def can_create_route(user: object) -> bool:
    """
    Check if user can create a route.
    
    Args:
        user: The user attempting to create
    
    Returns:
        True if user is authenticated
    """
    if not user or not user.is_authenticated:
        return False
    return True


# SafetyRating permissions
def can_create_safety_rating(user: object) -> bool:
    """
    Check if user can create a safety rating.

    Args:
        user: The user attempting to create

    Returns:
        True if user is authenticated
    """
    if not user or not user.is_authenticated:
        return False
    return True


def can_create_route_safety_rating(user: object) -> bool:
    """Backwards-compatible alias."""
    return can_create_safety_rating(user)


def can_edit_safety_rating(user: object, rating: SafetyRating) -> bool:
    """
    Check if user can edit a safety rating (must be creator or staff).

    Args:
        user: The user attempting to edit
        rating: The rating object

    Returns:
        True if creator or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if user.is_staff:
        return True

    # Only the user who created the rating can edit it
    return user == rating.user


def can_edit_route_safety_rating(user: object, rating: SafetyRating) -> bool:
    """Backwards-compatible alias."""
    return can_edit_safety_rating(user, rating)


def can_delete_safety_rating(user: object, rating: SafetyRating) -> bool:
    """
    Check if user can delete a safety rating (must be creator or staff).

    Args:
        user: The user attempting to delete
        rating: The rating object

    Returns:
        True if creator or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if user.is_staff:
        return True

    # Only the user who created the rating can delete it
    return user == rating.user


def can_delete_route_safety_rating(user: object, rating: SafetyRating) -> bool:
    """Backwards-compatible alias."""
    return can_delete_safety_rating(user, rating)


# WeatherSnapshot permissions
def can_view_weather_snapshot(user: object, snapshot: WeatherSnapshot) -> bool:
    """
    Check if user can view a weather snapshot (all snapshots are publicly viewable).
    
    Args:
        user: The user attempting to view
        snapshot: The snapshot object
    
    Returns:
        True, as all snapshots are public
    """
    return True


def can_create_weather_snapshot(user: object) -> bool:
    """
    Check if user can create a weather snapshot (staff only).
    
    Args:
        user: The user attempting to create
    
    Returns:
        True if user is staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False
    return user.is_staff


class RouteOwnerRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure only the route owner can access the view."""
    
    def test_func(self) -> bool:
        route = self.get_object()
        return self.request.user == route.owner or self.request.user.is_staff
    
    def handle_no_permission(self):
        raise PermissionDenied("You do not have permission to access this route")


class SafetyRatingOwnerRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure only the rating creator can access the view."""

    def test_func(self) -> bool:
        rating = self.get_object()
        return self.request.user == rating.user or self.request.user.is_staff

    def handle_no_permission(self):
        raise PermissionDenied("You do not have permission to access this rating")


class RouteSafetyRatingOwnerRequiredMixin(SafetyRatingOwnerRequiredMixin):
    """Backwards-compatible alias."""


class VenueCheckInOwnerRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure only the check-in creator can access the view."""
    
    def test_func(self) -> bool:
        checkin = self.get_object()
        return self.request.user == checkin.user or self.request.user.is_staff
    
    def handle_no_permission(self):
        raise PermissionDenied("You do not have permission to access this check-in")


class LocationStaffRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure only staff can access geography management views."""
    
    def test_func(self) -> bool:
        return self.request.user.is_staff
    
    def handle_no_permission(self):
        raise PermissionDenied("Staff access required for location management")
