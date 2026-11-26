"""Bookings permissions module."""
from django.core.exceptions import PermissionDenied
from django.contrib.auth.mixins import UserPassesTestMixin
from bookings.models import Booking


def can_manage_booking(user: object, booking: Booking) -> bool:
    """Check if user can manage booking."""
    if not user or not user.is_authenticated:
        return False
    if user.is_staff:
        return True
    if not hasattr(user, "profile"):
        return False
    return user.profile == booking.profile


class BookingOwnerRequiredMixin(UserPassesTestMixin):
    def test_func(self) -> bool:
        booking = self.get_object()
        user = self.request.user
        if user.is_staff:
            return True
        if not hasattr(user, "profile"):
            return False
        return user.profile == booking.profile
    def handle_no_permission(self):
        raise PermissionDenied("You do not own this booking")
