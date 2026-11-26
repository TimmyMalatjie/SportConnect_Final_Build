"""Moderation permissions module."""
from django.core.exceptions import PermissionDenied
from django.contrib.auth.mixins import UserPassesTestMixin


def can_file_report(user: object) -> bool:
    """Check if user can file a report."""
    if not user or not user.is_authenticated:
        return False
    return True


def can_manage_moderation(user: object) -> bool:
    """Check if user can manage moderation."""
    if not user or not user.is_authenticated:
        return False
    return user.is_staff


class ModerationStaffRequiredMixin(UserPassesTestMixin):
    def test_func(self) -> bool:
        return self.request.user.is_staff
    def handle_no_permission(self):
        raise PermissionDenied("Moderation staff access required")
