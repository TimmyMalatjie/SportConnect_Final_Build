"""Coaching permissions module."""
from django.core.exceptions import PermissionDenied
from django.contrib.auth.mixins import UserPassesTestMixin
from coaching.models import CoachingRelationship


def can_manage_coaching_relationship(user: object, relationship: CoachingRelationship) -> bool:
    """Check if user can manage coaching relationship."""
    if not user or not user.is_authenticated:
        return False
    if user.is_staff:
        return True
    if not hasattr(user, "profile"):
        return False
    return user.profile == relationship.coach


def can_view_coaching_data(user: object, relationship: CoachingRelationship) -> bool:
    """Check if user can view coaching data."""
    if not user or not user.is_authenticated:
        return False
    if user.is_staff:
        return True
    if not hasattr(user, "profile"):
        return False
    return user.profile in [relationship.coach, relationship.client]


class CoachRequiredMixin(UserPassesTestMixin):
    def test_func(self) -> bool:
        relationship = self.get_object()
        user = self.request.user
        if user.is_staff:
            return True
        if not hasattr(user, "profile"):
            return False
        return user.profile == relationship.coach
    def handle_no_permission(self):
        raise PermissionDenied("Coach access required")
