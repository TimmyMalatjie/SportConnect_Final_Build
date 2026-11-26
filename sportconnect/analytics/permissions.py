"""Analytics permissions module."""
from django.core.exceptions import PermissionDenied
from django.contrib.auth.mixins import UserPassesTestMixin


def can_view_analytics(user: object, profile) -> bool:
    """Check if user can view analytics."""
    if not user or not user.is_authenticated:
        return False
    if user.is_staff:
        return True
    if not hasattr(user, "profile"):
        return False
    return user.profile == profile


class AnalyticsAccessRequiredMixin(UserPassesTestMixin):
    def test_func(self) -> bool:
        user = self.request.user
        return user.is_staff or (hasattr(user, "profile") and user.profile == self.get_object())
    def handle_no_permission(self):
        raise PermissionDenied("You do not have permission to view this analytics")
