"""
Athletes permissions module.

Permission checks for athlete models using role-based access control.
"""

from django.contrib.auth.mixins import UserPassesTestMixin
from django.core.exceptions import PermissionDenied

from athletes.models import (
    BodyMeasurement,
    PerformanceMetric,
    PersonalRecord,
    Goal,
    GoalMilestone,
    TrainingLoadSnapshot,
    CompetitionEntry,
    CompetitionChecklistItem,
    CompetitionReflection,
)
from profiles.models import Profile


# BodyMeasurement permissions
def can_view_body_measurement(user: object, measurement: BodyMeasurement) -> bool:
    """
    Check if user can view a body measurement.

    Args:
        user: The user attempting to view
        measurement: The body measurement

    Returns:
        True if user is the profile owner or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if user.is_staff:
        return True

    # User can view their own profile's measurements
    if hasattr(user, "profile") and user.profile == measurement.profile:
        return True

    return False


def can_edit_body_measurement(user: object, measurement: BodyMeasurement) -> bool:
    """
    Check if user can edit a body measurement.

    Args:
        user: The user attempting to edit
        measurement: The body measurement

    Returns:
        True if user is the profile owner or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if user.is_staff:
        return True

    if hasattr(user, "profile") and user.profile == measurement.profile:
        return True

    return False


def can_delete_body_measurement(user: object, measurement: BodyMeasurement) -> bool:
    """
    Check if user can delete a body measurement.

    Args:
        user: The user attempting to delete
        measurement: The body measurement

    Returns:
        True if user is the profile owner, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if hasattr(user, "profile") and user.profile == measurement.profile:
        return True

    return False


# PerformanceMetric permissions
def can_view_performance_metric(user: object, metric: PerformanceMetric) -> bool:
    """
    Check if user can view a performance metric.

    Args:
        user: The user attempting to view
        metric: The performance metric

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


def can_edit_performance_metric(user: object, metric: PerformanceMetric) -> bool:
    """
    Check if user can edit a performance metric.

    Args:
        user: The user attempting to edit
        metric: The performance metric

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


def can_delete_performance_metric(user: object, metric: PerformanceMetric) -> bool:
    """
    Check if user can delete a performance metric.

    Args:
        user: The user attempting to delete
        metric: The performance metric

    Returns:
        True if user is the profile owner, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if hasattr(user, "profile") and user.profile == metric.profile:
        return True

    return False


# PersonalRecord permissions
def can_view_personal_record(user: object, record: PersonalRecord) -> bool:
    """
    Check if user can view a personal record.

    Args:
        user: The user attempting to view
        record: The personal record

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


def can_edit_personal_record(user: object, record: PersonalRecord) -> bool:
    """
    Check if user can edit a personal record.

    Args:
        user: The user attempting to edit
        record: The personal record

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


def can_delete_personal_record(user: object, record: PersonalRecord) -> bool:
    """
    Check if user can delete a personal record.

    Args:
        user: The user attempting to delete
        record: The personal record

    Returns:
        True if user is the profile owner, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if hasattr(user, "profile") and user.profile == record.profile:
        return True

    return False


# Goal permissions
def can_view_goal(user: object, goal: Goal) -> bool:
    """
    Check if user can view a goal.

    Args:
        user: The user attempting to view
        goal: The goal

    Returns:
        True if user is the profile owner or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if user.is_staff:
        return True

    if hasattr(user, "profile") and user.profile == goal.profile:
        return True

    return False


def can_edit_goal(user: object, goal: Goal) -> bool:
    """
    Check if user can edit a goal.

    Args:
        user: The user attempting to edit
        goal: The goal

    Returns:
        True if user is the profile owner or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if user.is_staff:
        return True

    if hasattr(user, "profile") and user.profile == goal.profile:
        return True

    return False


def can_delete_goal(user: object, goal: Goal) -> bool:
    """
    Check if user can delete a goal.

    Args:
        user: The user attempting to delete
        goal: The goal

    Returns:
        True if user is the profile owner, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if hasattr(user, "profile") and user.profile == goal.profile:
        return True

    return False


# GoalMilestone permissions
def can_manage_milestone(user: object, milestone: GoalMilestone) -> bool:
    """
    Check if user can manage a goal milestone.

    Args:
        user: The user attempting to manage
        milestone: The milestone

    Returns:
        True if user is the profile owner or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if user.is_staff:
        return True

    if hasattr(user, "profile") and user.profile == milestone.goal.profile:
        return True

    return False


# TrainingLoadSnapshot permissions
def can_view_training_load_snapshot(user: object, snapshot: TrainingLoadSnapshot) -> bool:
    """
    Check if user can view a training load snapshot.

    Args:
        user: The user attempting to view
        snapshot: The snapshot

    Returns:
        True if user is the profile owner or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if user.is_staff:
        return True

    if hasattr(user, "profile") and user.profile == snapshot.profile:
        return True

    return False


# CompetitionEntry permissions
def can_view_competition_entry(user: object, entry: CompetitionEntry) -> bool:
    """
    Check if user can view a competition entry.

    Args:
        user: The user attempting to view
        entry: The competition entry

    Returns:
        True if user is the profile owner or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if user.is_staff:
        return True

    if hasattr(user, "profile") and user.profile == entry.profile:
        return True

    return False


def can_edit_competition_entry(user: object, entry: CompetitionEntry) -> bool:
    """
    Check if user can edit a competition entry.

    Args:
        user: The user attempting to edit
        entry: The competition entry

    Returns:
        True if user is the profile owner or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if user.is_staff:
        return True

    if hasattr(user, "profile") and user.profile == entry.profile:
        return True

    return False


def can_delete_competition_entry(user: object, entry: CompetitionEntry) -> bool:
    """
    Check if user can delete a competition entry.

    Args:
        user: The user attempting to delete
        entry: The competition entry

    Returns:
        True if user is the profile owner, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if hasattr(user, "profile") and user.profile == entry.profile:
        return True

    return False


# CompetitionChecklistItem permissions
def can_manage_checklist_item(user: object, item: CompetitionChecklistItem) -> bool:
    """
    Check if user can manage a competition checklist item.

    Args:
        user: The user attempting to manage
        item: The checklist item

    Returns:
        True if user is the profile owner or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if user.is_staff:
        return True

    if hasattr(user, "profile") and user.profile == item.entry.profile:
        return True

    return False


# CompetitionReflection permissions
def can_view_competition_reflection(user: object, reflection: CompetitionReflection) -> bool:
    """
    Check if user can view a competition reflection.

    Args:
        user: The user attempting to view
        reflection: The reflection

    Returns:
        True if user is the profile owner or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if user.is_staff:
        return True

    if hasattr(user, "profile") and user.profile == reflection.entry.profile:
        return True

    return False


def can_edit_competition_reflection(user: object, reflection: CompetitionReflection) -> bool:
    """
    Check if user can edit a competition reflection.

    Args:
        user: The user attempting to edit
        reflection: The reflection

    Returns:
        True if user is the profile owner or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if user.is_staff:
        return True

    if hasattr(user, "profile") and user.profile == reflection.entry.profile:
        return True

    return False


class AthleteOwnerRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure only the profile owner or staff can access athlete data."""

    def test_func(self) -> bool:
        obj = self.get_object()
        user = self.request.user
        if user.is_staff:
            return True
        return hasattr(user, "profile") and user.profile == obj.profile

    def handle_no_permission(self):
        raise PermissionDenied("You do not have permission to access this athlete data")


class GoalOwnerRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure only the goal owner or staff can manage goals."""

    def test_func(self) -> bool:
        goal = self.get_object()
        user = self.request.user
        if user.is_staff:
            return True
        return hasattr(user, "profile") and user.profile == goal.profile

    def handle_no_permission(self):
        raise PermissionDenied("You do not have permission to manage this goal")


class CompetitionEntryOwnerRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure only the competition owner or staff can manage entries."""

    def test_func(self) -> bool:
        entry = self.get_object()
        user = self.request.user
        if user.is_staff:
            return True
        return hasattr(user, "profile") and user.profile == entry.profile

    def handle_no_permission(self):
        raise PermissionDenied("You do not have permission to manage this competition entry")
