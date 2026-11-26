"""Notifications permissions module."""
from django.core.exceptions import PermissionDenied
from django.contrib.auth.mixins import UserPassesTestMixin
from notifications.models import Notification, NotificationPreference, DeviceToken


def can_view_notification(user: object, notification: Notification) -> bool:
    """Check if user can view notification."""
    if not user or not user.is_authenticated:
        return False
    if user.is_staff:
        return True
    if not hasattr(user, "profile"):
        return False
    return user.profile == notification.recipient


def can_manage_preferences(user: object, preference: NotificationPreference) -> bool:
    """Check if user can manage notification preferences."""
    if not user or not user.is_authenticated:
        return False
    if user.is_staff:
        return True
    return user == preference.user


class NotificationRecipientRequiredMixin(UserPassesTestMixin):
    def test_func(self) -> bool:
        notification = self.get_object()
        user = self.request.user
        if user.is_staff:
            return True
        if not hasattr(user, "profile"):
            return False
        return user.profile == notification.recipient
    def handle_no_permission(self):
        raise PermissionDenied("This notification is not for you")
