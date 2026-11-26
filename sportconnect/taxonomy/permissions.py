"""
Taxonomy permissions module.

Permission checks for Sport, Interest, UserInterest, and Hashtag models.
"""

from django.contrib.auth.mixins import UserPassesTestMixin
from django.core.exceptions import PermissionDenied

from accounts.models import User
from taxonomy.models import Sport, Interest, UserInterest, Hashtag


def can_view_sport(user: object, sport: Sport) -> bool:
    """
    Check if user can view a sport (all sports are publicly viewable).
    
    Args:
        user: The user attempting to view
        sport: The sport object
    
    Returns:
        True, as all sports are public
    """
    return True


def can_edit_sport(user: object, sport: Sport) -> bool:
    """
    Check if user can edit a sport (staff only).
    
    Args:
        user: The user attempting to edit
        sport: The sport object
    
    Returns:
        True if user is staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False
    return user.is_staff


def can_view_interest(user: object, interest: Interest) -> bool:
    """
    Check if user can view an interest (all interests are publicly viewable).
    
    Args:
        user: The user attempting to view
        interest: The interest object
    
    Returns:
        True, as all interests are public
    """
    return True


def can_edit_interest(user: object, interest: Interest) -> bool:
    """
    Check if user can edit an interest (staff only).
    
    Args:
        user: The user attempting to edit
        interest: The interest object
    
    Returns:
        True if user is staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False
    return user.is_staff


def can_view_user_interest(user: object, user_interest: UserInterest) -> bool:
    """
    Check if user can view another user's interests.
    
    Args:
        user: The user attempting to view
        user_interest: The user interest object
    
    Returns:
        True if own interests or user is staff
    """
    if not user or not user.is_authenticated:
        return False
    
    if user.is_staff:
        return True
    
    # Users can always view their own interests
    if user == user_interest.user:
        return True
    
    return False


def can_add_user_interest(user: object) -> bool:
    """
    Check if user can add interests to their profile.
    
    Args:
        user: The user attempting to add
    
    Returns:
        True if user is authenticated
    """
    if not user or not user.is_authenticated:
        return False
    return True


def can_delete_user_interest(user: object, user_interest: UserInterest) -> bool:
    """
    Check if user can delete a user interest.
    
    Args:
        user: The user attempting to delete
        user_interest: The user interest object
    
    Returns:
        True if own interest or staff
    """
    if not user or not user.is_authenticated:
        return False
    
    if user.is_staff:
        return True
    
    # Only the user can delete their own interests
    return user == user_interest.user


def can_view_hashtag(user: object, hashtag: Hashtag) -> bool:
    """
    Check if user can view a hashtag (all hashtags are publicly viewable).
    
    Args:
        user: The user attempting to view
        hashtag: The hashtag object
    
    Returns:
        True, as all hashtags are public
    """
    return True


def can_edit_hashtag(user: object, hashtag: Hashtag) -> bool:
    """
    Check if user can edit a hashtag (staff only).
    
    Args:
        user: The user attempting to edit
        hashtag: The hashtag object
    
    Returns:
        True if user is staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False
    return user.is_staff


class SportViewRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure user has permission to view a sport."""
    
    def test_func(self) -> bool:
        sport = self.get_object()
        return can_view_sport(self.request.user, sport)
    
    def handle_no_permission(self):
        raise PermissionDenied("You do not have permission to view this sport")


class SportEditRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure user has permission to edit a sport (staff only)."""
    
    def test_func(self) -> bool:
        sport = self.get_object()
        return can_edit_sport(self.request.user, sport)
    
    def handle_no_permission(self):
        raise PermissionDenied("You do not have permission to edit this sport")


class InterestViewRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure user has permission to view an interest."""
    
    def test_func(self) -> bool:
        interest = self.get_object()
        return can_view_interest(self.request.user, interest)
    
    def handle_no_permission(self):
        raise PermissionDenied("You do not have permission to view this interest")


class InterestEditRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure user has permission to edit an interest (staff only)."""
    
    def test_func(self) -> bool:
        interest = self.get_object()
        return can_edit_interest(self.request.user, interest)
    
    def handle_no_permission(self):
        raise PermissionDenied("You do not have permission to edit this interest")


class UserInterestOwnerRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure user can only manage their own user interests."""
    
    def test_func(self) -> bool:
        user_interest = self.get_object()
        return self.request.user == user_interest.user or self.request.user.is_staff
    
    def handle_no_permission(self):
        raise PermissionDenied("You can only manage your own interests")


class HashtagEditRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure user has permission to edit a hashtag (staff only)."""
    
    def test_func(self) -> bool:
        hashtag = self.get_object()
        return can_edit_hashtag(self.request.user, hashtag)
    
    def handle_no_permission(self):
        raise PermissionDenied("You do not have permission to edit this hashtag")
