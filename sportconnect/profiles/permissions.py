"""
Profiles permissions module.

Permission checks for Profile and related models.
"""

from django.contrib.auth.mixins import UserPassesTestMixin
from django.core.exceptions import PermissionDenied

from accounts.models import User
from profiles.models import (
    Profile, AthleteProfile, ProfessionalProfile,
    Qualification, Specialization, Achievement
)


# Profile permissions
def can_view_profile(user: object, profile: Profile) -> bool:
    """
    Check if user can view a profile (public profiles or own/staff).
    
    Args:
        user: The user attempting to view
        profile: The profile object
    
    Returns:
        True if user can view, False otherwise
    """
    if not user or not user.is_authenticated:
        # Public profiles can be viewed by anyone
        return True
    
    # Users can view their own profile
    if user == profile.user:
        return True
    
    # Staff can view any profile
    if user.is_staff:
        return True
    
    return True  # Profiles are public by default


def can_edit_profile(user: object, profile: Profile) -> bool:
    """
    Check if user can edit a profile (owner and staff only).
    
    Args:
        user: The user attempting to edit
        profile: The profile object
    
    Returns:
        True if user can edit, False otherwise
    """
    if not user or not user.is_authenticated:
        return False
    
    # Users can edit their own profile
    if user == profile.user:
        return True
    
    # Staff can edit any profile
    if user.is_staff:
        return True
    
    return False


def can_view_athlete_profile(user: object, athlete_profile: AthleteProfile) -> bool:
    """
    Check if user can view an athlete profile (same as profile permissions).
    
    Args:
        user: The user attempting to view
        athlete_profile: The athlete profile object
    
    Returns:
        True if user can view
    """
    return can_view_profile(user, athlete_profile.profile)


def can_edit_athlete_profile(user: object, athlete_profile: AthleteProfile) -> bool:
    """
    Check if user can edit an athlete profile (owner and staff only).
    
    Args:
        user: The user attempting to edit
        athlete_profile: The athlete profile object
    
    Returns:
        True if user can edit
    """
    return can_edit_profile(user, athlete_profile.profile)


def can_view_professional_profile(user: object, professional_profile: ProfessionalProfile) -> bool:
    """
    Check if user can view a professional profile (same as profile permissions).
    
    Args:
        user: The user attempting to view
        professional_profile: The professional profile object
    
    Returns:
        True if user can view
    """
    return can_view_profile(user, professional_profile.profile)


def can_edit_professional_profile(user: object, professional_profile: ProfessionalProfile) -> bool:
    """
    Check if user can edit a professional profile (owner and staff only).
    
    Args:
        user: The user attempting to edit
        professional_profile: The professional profile object
    
    Returns:
        True if user can edit
    """
    return can_edit_profile(user, professional_profile.profile)


# Qualification permissions
def can_manage_qualification(user: object, qualification: Qualification) -> bool:
    """
    Check if user can manage a qualification (profile owner and staff only).
    
    Args:
        user: The user attempting to manage
        qualification: The qualification object
    
    Returns:
        True if user can manage
    """
    if not user or not user.is_authenticated:
        return False
    
    # Profile owner can manage
    if user == qualification.profile.user:
        return True
    
    # Staff can manage
    if user.is_staff:
        return True
    
    return False


def can_view_qualification(user: object, qualification: Qualification) -> bool:
    """
    Check if user can view a qualification (public or owner/staff).
    
    Args:
        user: The user attempting to view
        qualification: The qualification object
    
    Returns:
        True if user can view
    """
    # Qualifications are public by default
    return True


# Specialization permissions
def can_manage_specialization(user: object, specialization: Specialization) -> bool:
    """
    Check if user can manage a specialization (profile owner and staff only).
    
    Args:
        user: The user attempting to manage
        specialization: The specialization object
    
    Returns:
        True if user can manage
    """
    if not user or not user.is_authenticated:
        return False
    
    # Profile owner can manage
    if user == specialization.profile.user:
        return True
    
    # Staff can manage
    if user.is_staff:
        return True
    
    return False


def can_view_specialization(user: object, specialization: Specialization) -> bool:
    """
    Check if user can view a specialization (public or owner/staff).
    
    Args:
        user: The user attempting to view
        specialization: The specialization object
    
    Returns:
        True if user can view
    """
    # Specializations are public by default
    return True


# Achievement permissions
def can_manage_achievement(user: object, achievement: Achievement) -> bool:
    """
    Check if user can manage an achievement (profile owner and staff only).
    
    Args:
        user: The user attempting to manage
        achievement: The achievement object
    
    Returns:
        True if user can manage
    """
    if not user or not user.is_authenticated:
        return False
    
    # Profile owner can manage
    if user == achievement.profile.user:
        return True
    
    # Staff can manage
    if user.is_staff:
        return True
    
    return False


def can_view_achievement(user: object, achievement: Achievement) -> bool:
    """
    Check if user can view an achievement (public or owner/staff).
    
    Args:
        user: The user attempting to view
        achievement: The achievement object
    
    Returns:
        True if user can view
    """
    # Achievements are public by default
    return True


class ProfileOwnerRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure only the profile owner or staff can access."""
    
    def test_func(self) -> bool:
        profile = self.get_object()
        return can_edit_profile(self.request.user, profile)
    
    def handle_no_permission(self):
        raise PermissionDenied("You do not have permission to access this profile")


class QualificationOwnerRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure only the profile owner or staff can manage qualifications."""
    
    def test_func(self) -> bool:
        qualification = self.get_object()
        return can_manage_qualification(self.request.user, qualification)
    
    def handle_no_permission(self):
        raise PermissionDenied("You do not have permission to manage this qualification")


class SpecializationOwnerRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure only the profile owner or staff can manage specializations."""
    
    def test_func(self) -> bool:
        specialization = self.get_object()
        return can_manage_specialization(self.request.user, specialization)
    
    def handle_no_permission(self):
        raise PermissionDenied("You do not have permission to manage this specialization")


class AchievementOwnerRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure only the profile owner or staff can manage achievements."""
    
    def test_func(self) -> bool:
        achievement = self.get_object()
        return can_manage_achievement(self.request.user, achievement)
    
    def handle_no_permission(self):
        raise PermissionDenied("You do not have permission to manage this achievement")
