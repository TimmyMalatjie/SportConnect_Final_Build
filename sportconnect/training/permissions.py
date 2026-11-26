"""
Training permissions module.

Permission checks for training models using role-based access control.
"""

from django.contrib.auth.mixins import UserPassesTestMixin
from django.core.exceptions import PermissionDenied

from training.models import (
    Exercise,
    TrainingPlan,
    TrainingPhase,
    PlannedSession,
    WorkoutSession,
    WorkoutEntry,
    WorkoutPartner,
)


# Exercise permissions
def can_view_exercise(user: object) -> bool:
    """
    Check if user can view exercises (all authenticated users).

    Args:
        user: The user

    Returns:
        True if user is authenticated, False otherwise
    """
    if not user or not user.is_authenticated:
        return False
    return True


def can_create_exercise(user: object) -> bool:
    """
    Check if user can create exercises (staff only).

    Args:
        user: The user

    Returns:
        True if user is staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False
    return user.is_staff


def can_edit_exercise(user: object) -> bool:
    """
    Check if user can edit exercises (staff only).

    Args:
        user: The user

    Returns:
        True if user is staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False
    return user.is_staff


# TrainingPlan permissions
def can_view_training_plan(user: object, plan) -> bool:
    """
    Check if user can view a training plan.

    Args:
        user: The user
        plan: The training plan

    Returns:
        True if user is the owner or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if user.is_staff:
        return True

    if hasattr(user, "profile") and user.profile == plan.profile:
        return True

    return False


def can_create_training_plan(user: object) -> bool:
    """
    Check if user can create a training plan.

    Args:
        user: The user

    Returns:
        True if user is authenticated, False otherwise
    """
    if not user or not user.is_authenticated:
        return False
    return True


def can_edit_training_plan(user: object, plan) -> bool:
    """
    Check if user can edit a training plan.

    Args:
        user: The user
        plan: The training plan

    Returns:
        True if user is the owner or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if user.is_staff:
        return True

    if hasattr(user, "profile") and user.profile == plan.profile:
        return True

    return False


def can_delete_training_plan(user: object, plan) -> bool:
    """
    Check if user can delete a training plan.

    Args:
        user: The user
        plan: The training plan

    Returns:
        True if user is the owner, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if hasattr(user, "profile") and user.profile == plan.profile:
        return True

    return False


# TrainingPhase permissions
def can_manage_training_phase(user: object, phase: TrainingPhase) -> bool:
    """
    Check if user can manage a training phase.

    Args:
        user: The user
        phase: The training phase

    Returns:
        True if user is the plan owner or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if user.is_staff:
        return True

    if hasattr(user, "profile") and user.profile == phase.plan.profile:
        return True

    return False


# PlannedSession permissions
def can_view_planned_session(user: object, session: PlannedSession) -> bool:
    """
    Check if user can view a planned session.

    Args:
        user: The user
        session: The planned session

    Returns:
        True if user is the plan owner or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if user.is_staff:
        return True

    if hasattr(user, "profile") and user.profile == session.phase.plan.profile:
        return True

    return False


def can_manage_planned_session(user: object, session: PlannedSession) -> bool:
    """
    Check if user can manage a planned session.

    Args:
        user: The user
        session: The planned session

    Returns:
        True if user is the plan owner or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if user.is_staff:
        return True

    if hasattr(user, "profile") and user.profile == session.phase.plan.profile:
        return True

    return False


# WorkoutSession permissions
def can_view_workout_session(user: object, session: WorkoutSession) -> bool:
    """
    Check if user can view a workout session.

    Args:
        user: The user
        session: The workout session

    Returns:
        True if user is the owner or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if user.is_staff:
        return True

    if hasattr(user, "profile") and user.profile == session.profile:
        return True

    return False


def can_create_workout_session(user: object) -> bool:
    """
    Check if user can create a workout session.

    Args:
        user: The user

    Returns:
        True if user is authenticated, False otherwise
    """
    if not user or not user.is_authenticated:
        return False
    return True


def can_edit_workout_session(user: object, session: WorkoutSession) -> bool:
    """
    Check if user can edit a workout session.

    Args:
        user: The user
        session: The workout session

    Returns:
        True if user is the owner or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if user.is_staff:
        return True

    if hasattr(user, "profile") and user.profile == session.profile:
        return True

    return False


def can_delete_workout_session(user: object, session: WorkoutSession) -> bool:
    """
    Check if user can delete a workout session.

    Args:
        user: The user
        session: The workout session

    Returns:
        True if user is the owner, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if hasattr(user, "profile") and user.profile == session.profile:
        return True

    return False


# WorkoutEntry permissions
def can_manage_workout_entry(user: object, entry: WorkoutEntry) -> bool:
    """
    Check if user can manage a workout entry.

    Args:
        user: The user
        entry: The workout entry

    Returns:
        True if user is the session owner or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if user.is_staff:
        return True

    if hasattr(user, "profile") and user.profile == entry.session.profile:
        return True

    return False


# WorkoutPartner permissions
def can_view_workout_partner(user: object, partner: WorkoutPartner) -> bool:
    """
    Check if user can view a workout partner relationship.

    Args:
        user: The user
        partner: The workout partner relationship

    Returns:
        True if user is involved in the relationship or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if user.is_staff:
        return True

    if hasattr(user, "profile"):
        if user.profile == partner.profile or user.profile == partner.partner:
            return True

    return False


def can_manage_workout_partner(user: object, partner: WorkoutPartner) -> bool:
    """
    Check if user can manage a workout partner relationship.

    Args:
        user: The user
        partner: The workout partner relationship

    Returns:
        True if user is involved in the relationship or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if user.is_staff:
        return True

    if hasattr(user, "profile"):
        if user.profile == partner.profile or user.profile == partner.partner:
            return True

    return False


class TrainingPlanOwnerRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure only the plan owner or staff can access."""

    def test_func(self) -> bool:
        plan = self.get_object()
        user = self.request.user
        if user.is_staff:
            return True
        return hasattr(user, "profile") and user.profile == plan.profile

    def handle_no_permission(self):
        raise PermissionDenied("You do not have permission to access this training plan")


class WorkoutSessionOwnerRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure only the session owner or staff can access."""

    def test_func(self) -> bool:
        session = self.get_object()
        user = self.request.user
        if user.is_staff:
            return True
        return hasattr(user, "profile") and user.profile == session.profile

    def handle_no_permission(self):
        raise PermissionDenied("You do not have permission to access this workout session")


class ExerciseViewRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure user is authenticated to view exercises."""

    def test_func(self) -> bool:
        return self.request.user.is_authenticated

    def handle_no_permission(self):
        raise PermissionDenied("You must be authenticated to view exercises")


class ExerciseEditRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure only staff can edit exercises."""

    def test_func(self) -> bool:
        return self.request.user.is_staff

    def handle_no_permission(self):
        raise PermissionDenied("Staff access required to edit exercises")
