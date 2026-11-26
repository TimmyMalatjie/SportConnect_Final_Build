"""
Accounts permissions module.

Permission checks for User, EmailVerificationToken, PhoneVerificationCode, and TwoFactorDevice models.
"""

from django.contrib.auth.mixins import UserPassesTestMixin
from django.core.exceptions import PermissionDenied

from accounts.models import User, EmailVerificationToken, PhoneVerificationCode, TwoFactorDevice, SocialLoginLink


# User permissions
def can_view_user(viewer: object, user: User) -> bool:
    """
    Check if viewer can see a user's account (own account or staff).
    
    Args:
        viewer: The user attempting to view
        user: The user being viewed
    
    Returns:
        True if viewer is the same user or staff, False otherwise
    """
    if not viewer or not viewer.is_authenticated:
        return False
    
    # Users can view their own account
    if viewer == user:
        return True
    
    # Staff can view any account
    if viewer.is_staff:
        return True
    
    return False


def can_edit_user(user: object, target: User) -> bool:
    """
    Check if user can edit a user account (own account or staff).
    
    Args:
        user: The user attempting to edit
        target: The user account being edited
    
    Returns:
        True if user is the same or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False
    
    # Users can edit their own account
    if user == target:
        return True
    
    # Only staff can edit other accounts
    if user.is_staff:
        return True
    
    return False


def can_delete_user(user: object, target: User) -> bool:
    """
    Check if user can delete a user account (own account or superuser).
    
    Args:
        user: The user attempting to delete
        target: The user account being deleted
    
    Returns:
        True if user is superuser, False otherwise
    """
    if not user or not user.is_authenticated:
        return False
    
    # Only superusers can delete accounts
    return user.is_superuser


def can_manage_roles(user: object) -> bool:
    """
    Check if user can manage user roles (staff only).
    
    Args:
        user: The user attempting to manage roles
    
    Returns:
        True if user is staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False
    return user.is_staff


def can_view_email_verification_token(user: object, token: EmailVerificationToken) -> bool:
    """
    Check if user can view an email verification token (own or staff).
    
    Args:
        user: The user attempting to view
        token: The token
    
    Returns:
        True if user owns it or is staff
    """
    if not user or not user.is_authenticated:
        return False
    
    if user.is_staff:
        return True
    
    return user == token.user


def can_view_phone_verification_code(user: object, code: PhoneVerificationCode) -> bool:
    """
    Check if user can view a phone verification code (own or staff).
    
    Args:
        user: The user attempting to view
        code: The code
    
    Returns:
        True if user owns it or is staff
    """
    if not user or not user.is_authenticated:
        return False
    
    if user.is_staff:
        return True
    
    return user == code.user


def can_manage_two_factor(user: object, device: TwoFactorDevice) -> bool:
    """
    Check if user can manage a two-factor device (own or staff).
    
    Args:
        user: The user attempting to manage
        device: The device
    
    Returns:
        True if user owns it or is staff
    """
    if not user or not user.is_authenticated:
        return False
    
    if user.is_staff:
        return True
    
    return user == device.user


def can_add_two_factor_device(user: object) -> bool:
    """
    Check if user can add a two-factor device.
    
    Args:
        user: The user attempting to add
    
    Returns:
        True if user is authenticated
    """
    if not user or not user.is_authenticated:
        return False
    return True


def can_view_social_login_link(user: object, link: SocialLoginLink) -> bool:
    """
    Check if user can view a social login link (own or staff).
    
    Args:
        user: The user attempting to view
        link: The link
    
    Returns:
        True if user owns it or is staff
    """
    if not user or not user.is_authenticated:
        return False
    
    if user.is_staff:
        return True
    
    return user == link.user


def can_delete_social_login_link(user: object, link: SocialLoginLink) -> bool:
    """
    Check if user can delete a social login link (own or staff).
    
    Args:
        user: The user attempting to delete
        link: The link
    
    Returns:
        True if user owns it or is staff
    """
    if not user or not user.is_authenticated:
        return False
    
    if user.is_staff:
        return True
    
    return user == link.user


class UserViewRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure users can only view their own account or staff can view any."""
    
    def test_func(self) -> bool:
        target_user = self.get_object()
        return can_view_user(self.request.user, target_user)
    
    def handle_no_permission(self):
        raise PermissionDenied("You do not have permission to view this account")


class UserEditRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure users can only edit their own account or staff can edit any."""
    
    def test_func(self) -> bool:
        target_user = self.get_object()
        return can_edit_user(self.request.user, target_user)
    
    def handle_no_permission(self):
        raise PermissionDenied("You do not have permission to edit this account")


class UserDeleteRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure only superusers can delete accounts."""
    
    def test_func(self) -> bool:
        target_user = self.get_object()
        return can_delete_user(self.request.user, target_user)
    
    def handle_no_permission(self):
        raise PermissionDenied("You do not have permission to delete this account")


class TwoFactorDeviceOwnerRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure only the device owner or staff can manage."""
    
    def test_func(self) -> bool:
        device = self.get_object()
        return can_manage_two_factor(self.request.user, device)
    
    def handle_no_permission(self):
        raise PermissionDenied("You do not have permission to manage this device")


class RoleManagementRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure only staff can manage user roles."""
    
    def test_func(self) -> bool:
        return can_manage_roles(self.request.user)
    
    def handle_no_permission(self):
        raise PermissionDenied("Staff access required for role management")
