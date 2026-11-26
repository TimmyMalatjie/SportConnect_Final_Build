"""Marketing permissions module."""
from django.core.exceptions import PermissionDenied
from django.contrib.auth.mixins import UserPassesTestMixin


def can_manage_marketing(user: object) -> bool:
    """Check if user can manage marketing."""
    if not user or not user.is_authenticated:
        return False
    return user.is_staff


class MarketingStaffRequiredMixin(UserPassesTestMixin):
    def test_func(self) -> bool:
        return self.request.user.is_staff
    def handle_no_permission(self):
        raise PermissionDenied("Marketing staff access required")
