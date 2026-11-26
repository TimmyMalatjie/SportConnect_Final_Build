"""Events permissions module - access control for events."""

from django.contrib.auth.mixins import UserPassesTestMixin
from django.core.exceptions import PermissionDenied
from events.models import Event, EventRegistration, CarpoolOffer, VolunteerShift, VolunteerSignup


def can_view_event(user: object, event: Event) -> bool:
    """Check if user can view an event."""
    if not user or not user.is_authenticated:
        return False
    if user.is_staff:
        return True
    return event.status != "draft"


def can_register_event(user: object, event: Event) -> bool:
    """Check if user can register for an event."""
    if not user or not user.is_authenticated:
        return False
    if not hasattr(user, "profile"):
        return False
    return not EventRegistration.objects.filter(event=event, user=user).exists()


def can_manage_event(user: object, event: Event) -> bool:
    if not user or not user.is_authenticated:
        return False
    return user.is_staff or event.organizer == user


def can_manage_registration(user: object, registration: EventRegistration) -> bool:
    """Check if user can manage registration."""
    if not user or not user.is_authenticated:
        return False
    if user.is_staff:
        return True
    if not hasattr(user, "profile"):
        return False
    return user == registration.user


def can_manage_carpool_offer(user: object, offer: CarpoolOffer) -> bool:
    """Check if user can manage carpool offer."""
    if not user or not user.is_authenticated:
        return False
    if user.is_staff:
        return True
    if not hasattr(user, "profile"):
        return False
    return user == offer.driver


def can_volunteer_for_event(user: object, event: Event) -> bool:
    """Check if user can volunteer for an event."""
    if not user or not user.is_authenticated:
        return False
    if not hasattr(user, "profile"):
        return False
    return True


class EventOrganizerRequiredMixin(UserPassesTestMixin):
    def test_func(self) -> bool:
        event = self.get_object()
        return self.request.user.is_staff or event.organizer == self.request.user

    def handle_no_permission(self):
        raise PermissionDenied("Event organizer access required")


class EventRegistrationOwnerRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure user owns registration."""
    def test_func(self) -> bool:
        registration = self.get_object()
        user = self.request.user
        if user.is_staff:
            return True
        if not hasattr(user, "profile"):
            return False
        return user == registration.user
    def handle_no_permission(self):
        raise PermissionDenied("You do not own this registration")
