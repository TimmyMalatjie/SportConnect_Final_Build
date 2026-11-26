"""Discovery permissions module."""
from django.core.exceptions import PermissionDenied
from django.contrib.auth.mixins import UserPassesTestMixin
from discovery.models import SavedSearch, FeedPreference


def can_manage_saved_search(user: object, search: SavedSearch) -> bool:
    """Check if user can manage saved search."""
    if not user or not user.is_authenticated:
        return False
    if user.is_staff:
        return True
    if not hasattr(user, "profile"):
        return False
    return user.profile == search.profile


def can_manage_feed_preference(user: object, profile) -> bool:
    """Check if user can manage feed preferences."""
    if not user or not user.is_authenticated:
        return False
    if user.is_staff:
        return True
    if not hasattr(user, "profile"):
        return False
    return user.profile == profile


class SavedSearchOwnerRequiredMixin(UserPassesTestMixin):
    def test_func(self) -> bool:
        search = self.get_object()
        user = self.request.user
        if user.is_staff:
            return True
        if not hasattr(user, "profile"):
            return False
        return user.profile == search.profile
    def handle_no_permission(self):
        raise PermissionDenied("You do not own this search")
