"""
Wearables permissions module.

Permission checks for wearable device and activity data models.
"""

from django.contrib.auth.mixins import UserPassesTestMixin
from django.core.exceptions import PermissionDenied

from wearables.models import (
    WearableConnection,
    WearableSyncRun,
    WearableWebhookEvent,
    ImportedActivity,
    DailyActivitySummary,
    SleepRecord,
    RecoveryMetric,
    NutritionLogEntry,
)


# WearableConnection permissions
def can_view_wearable_connection(user: object, connection: WearableConnection) -> bool:
    """
    Check if user can view a wearable connection.

    Args:
        user: The user attempting to view
        connection: The wearable connection

    Returns:
        True if user is the profile owner or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if user.is_staff:
        return True

    if hasattr(user, "profile") and user.profile == connection.profile:
        return True

    return False


def can_manage_wearable_connection(user: object, connection: WearableConnection) -> bool:
    """
    Check if user can manage a wearable connection.

    Args:
        user: The user attempting to manage
        connection: The wearable connection

    Returns:
        True if user is the profile owner or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if user.is_staff:
        return True

    if hasattr(user, "profile") and user.profile == connection.profile:
        return True

    return False


def can_delete_wearable_connection(user: object, connection: WearableConnection) -> bool:
    """
    Check if user can delete a wearable connection.

    Args:
        user: The user attempting to delete
        connection: The wearable connection

    Returns:
        True if user is the profile owner, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if hasattr(user, "profile") and user.profile == connection.profile:
        return True

    return False


# WearableSyncRun permissions
def can_view_sync_run(user: object, sync_run: WearableSyncRun) -> bool:
    """
    Check if user can view a sync run.

    Args:
        user: The user attempting to view
        sync_run: The sync run

    Returns:
        True if user is the profile owner or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if user.is_staff:
        return True

    if hasattr(user, "profile") and user.profile == sync_run.connection.profile:
        return True

    return False


# WearableWebhookEvent permissions
def can_view_webhook_event(user: object, event: WearableWebhookEvent) -> bool:
    """
    Check if user can view a webhook event.

    Args:
        user: The user attempting to view
        event: The webhook event

    Returns:
        True if user is the profile owner or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if user.is_staff:
        return True

    if hasattr(user, "profile") and user.profile == event.connection.profile:
        return True

    return False


# ImportedActivity permissions
def can_view_imported_activity(user: object, activity: ImportedActivity) -> bool:
    """
    Check if user can view an imported activity.

    Args:
        user: The user attempting to view
        activity: The imported activity

    Returns:
        True if user is the profile owner or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if user.is_staff:
        return True

    if hasattr(user, "profile") and user.profile == activity.profile:
        return True

    return False


def can_delete_imported_activity(user: object, activity: ImportedActivity) -> bool:
    """
    Check if user can delete an imported activity.

    Args:
        user: The user attempting to delete
        activity: The imported activity

    Returns:
        True if user is the profile owner, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if hasattr(user, "profile") and user.profile == activity.profile:
        return True

    return False


# DailyActivitySummary permissions
def can_view_daily_activity_summary(user: object, summary: DailyActivitySummary) -> bool:
    """
    Check if user can view a daily activity summary.

    Args:
        user: The user attempting to view
        summary: The daily activity summary

    Returns:
        True if user is the profile owner or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if user.is_staff:
        return True

    if hasattr(user, "profile") and user.profile == summary.profile:
        return True

    return False


# SleepRecord permissions
def can_view_sleep_record(user: object, record: SleepRecord) -> bool:
    """
    Check if user can view a sleep record.

    Args:
        user: The user attempting to view
        record: The sleep record

    Returns:
        True if user is the profile owner or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if user.is_staff:
        return True

    if hasattr(user, "profile") and user.profile == record.profile:
        return True

    return False


def can_edit_sleep_record(user: object, record: SleepRecord) -> bool:
    """
    Check if user can edit a sleep record.

    Args:
        user: The user attempting to edit
        record: The sleep record

    Returns:
        True if user is the profile owner or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if user.is_staff:
        return True

    if hasattr(user, "profile") and user.profile == record.profile:
        return True

    return False


# RecoveryMetric permissions
def can_view_recovery_metric(user: object, metric: RecoveryMetric) -> bool:
    """
    Check if user can view a recovery metric.

    Args:
        user: The user attempting to view
        metric: The recovery metric

    Returns:
        True if user is the profile owner or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if user.is_staff:
        return True

    if hasattr(user, "profile") and user.profile == metric.profile:
        return True

    return False


# NutritionLogEntry permissions
def can_view_nutrition_log(user: object, log: NutritionLogEntry) -> bool:
    """
    Check if user can view a nutrition log entry.

    Args:
        user: The user attempting to view
        log: The nutrition log entry

    Returns:
        True if user is the profile owner or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if user.is_staff:
        return True

    if hasattr(user, "profile") and user.profile == log.profile:
        return True

    return False


def can_edit_nutrition_log(user: object, log: NutritionLogEntry) -> bool:
    """
    Check if user can edit a nutrition log entry.

    Args:
        user: The user attempting to edit
        log: The nutrition log entry

    Returns:
        True if user is the profile owner or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if user.is_staff:
        return True

    if hasattr(user, "profile") and user.profile == log.profile:
        return True

    return False


class WearableConnectionOwnerRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure only the connection owner or staff can access."""

    def test_func(self) -> bool:
        connection = self.get_object()
        user = self.request.user
        if user.is_staff:
            return True
        return hasattr(user, "profile") and user.profile == connection.profile

    def handle_no_permission(self):
        raise PermissionDenied("You do not have permission to access this wearable connection")


class WearableDataOwnerRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure only the data owner or staff can access wearable data."""

    def test_func(self) -> bool:
        obj = self.get_object()
        user = self.request.user
        if user.is_staff:
            return True
        if hasattr(user, "profile") and hasattr(obj, "profile"):
            return user.profile == obj.profile
        return False

    def handle_no_permission(self):
        raise PermissionDenied("You do not have permission to access this wearable data")
