"""
Health permissions module.

Permission checks for health and medical-related models.
"""

from django.contrib.auth.mixins import UserPassesTestMixin
from django.core.exceptions import PermissionDenied
from django.db import models

from core.permissions import has_capability
from health.models import (
    MedicalProfile,
    Allergy,
    Medication,
    Vaccination,
    InjuryRecord,
    PhysioSessionNote,
    RehabilitationProgram,
    RehabilitationLog,
    MedicalClearance,
    EmergencyContact,
    InsuranceDetail,
    HealthProvider,
    HealthDataShare,
)


def _owns_medical_profile(user, medical_profile: MedicalProfile) -> bool:
    """True when the user's profile owns the medical profile."""
    return hasattr(user, "profile") and user.profile == medical_profile.profile


def _has_active_share(user, medical_profile: MedicalProfile) -> bool:
    """True when the user is a current recipient of a data share."""
    from django.utils import timezone

    today = timezone.localdate()
    return HealthDataShare.objects.filter(
        medical_profile=medical_profile,
        recipient=user,
        is_active=True,
        revoked_on__isnull=True,
    ).filter(
        models.Q(expires_on__isnull=True) | models.Q(expires_on__gte=today)
    ).exists()


def _record_profile(record):
    """Return the Profile that owns a health record, or None."""
    medical_profile = getattr(record, "medical_profile", None)
    if medical_profile is None and hasattr(record, "program"):
        medical_profile = record.program.medical_profile
    if medical_profile is None and hasattr(record, "injury"):
        medical_profile = record.injury.medical_profile
    return getattr(medical_profile, "profile", None)


def can_view_medical_record(user: object, medical_profile: MedicalProfile) -> bool:
    """
    Check if user can view a medical record.

    Args:
        user: The user attempting to view
        medical_profile: The medical profile

    Returns:
        True if user is the athlete, an active share recipient, or staff
    """
    if not user or not user.is_authenticated:
        return False

    if has_capability(user, "health.records"):
        return True

    if _owns_medical_profile(user, medical_profile):
        return True

    return _has_active_share(user, medical_profile)


def can_edit_medical_record(user: object, medical_profile: MedicalProfile) -> bool:
    """
    Check if user can edit a medical record.

    Args:
        user: The user attempting to edit
        medical_profile: The medical profile

    Returns:
        True if user is the athlete or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if has_capability(user, "health.records"):
        return True

    return _owns_medical_profile(user, medical_profile)


# MedicalProfile permissions
def can_view_medical_profile(user: object, medical_profile: MedicalProfile) -> bool:
    """
    Check if user can view a medical profile.

    Args:
        user: The user attempting to view
        medical_profile: The medical profile

    Returns:
        True if user is the athlete or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if has_capability(user, "health.records"):
        return True

    return _owns_medical_profile(user, medical_profile)


def can_edit_medical_profile(user: object, medical_profile: MedicalProfile) -> bool:
    """
    Check if user can edit a medical profile.

    Args:
        user: The user attempting to edit
        medical_profile: The medical profile

    Returns:
        True if user is the athlete or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if has_capability(user, "health.records"):
        return True

    return _owns_medical_profile(user, medical_profile)


# Health record permissions (Allergies, Medications, Vaccinations, etc.)
def can_view_health_record(user: object, record) -> bool:
    """
    Check if user can view a health record.

    Args:
        user: The user attempting to view
        record: The health record

    Returns:
        True if user is the athlete or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if has_capability(user, "health.records"):
        return True

    athlete_profile = _record_profile(record)
    if athlete_profile and hasattr(user, "profile") and user.profile == athlete_profile:
        return True

    medical_profile = getattr(record, "medical_profile", None)
    if medical_profile is None and hasattr(record, "program"):
        medical_profile = record.program.medical_profile
    if medical_profile is not None and _has_active_share(user, medical_profile):
        return True

    return False


def can_edit_health_record(user: object, record) -> bool:
    """
    Check if user can edit a health record.

    Args:
        user: The user attempting to edit
        record: The health record

    Returns:
        True if user is the athlete or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if has_capability(user, "health.records"):
        return True

    athlete_profile = _record_profile(record)
    return bool(
        athlete_profile
        and hasattr(user, "profile")
        and user.profile == athlete_profile
    )


def can_delete_health_record(user: object, record) -> bool:
    """
    Check if user can delete a health record.

    Args:
        user: The user attempting to delete
        record: The health record

    Returns:
        True if user is the athlete, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    athlete_profile = _record_profile(record)
    return bool(
        athlete_profile
        and hasattr(user, "profile")
        and user.profile == athlete_profile
    )


# InjuryRecord specific permissions
def can_view_injury_record(user: object, injury: InjuryRecord) -> bool:
    """
    Check if user can view an injury record.

    Args:
        user: The user attempting to view
        injury: The injury record

    Returns:
        True if user is the athlete or staff, False otherwise
    """
    return can_view_health_record(user, injury)


def can_edit_injury_record(user: object, injury: InjuryRecord) -> bool:
    """
    Check if user can edit an injury record.

    Args:
        user: The user attempting to edit
        injury: The injury record

    Returns:
        True if user is the athlete or staff, False otherwise
    """
    return can_edit_health_record(user, injury)


# RehabilitationProgram permissions
def can_view_rehabilitation_program(user: object, program: RehabilitationProgram) -> bool:
    """
    Check if user can view a rehabilitation program.

    Args:
        user: The user attempting to view
        program: The rehabilitation program

    Returns:
        True if user is the athlete or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if has_capability(user, "health.records"):
        return True

    return _owns_medical_profile(user, program.medical_profile)


def can_manage_rehabilitation_program(user: object, program: RehabilitationProgram) -> bool:
    """
    Check if user can manage a rehabilitation program.

    Args:
        user: The user attempting to manage
        program: The rehabilitation program

    Returns:
        True if user is the athlete or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if has_capability(user, "health.records"):
        return True

    return _owns_medical_profile(user, program.medical_profile)


# HealthDataShare permissions
def can_view_health_data_share(user: object, share: HealthDataShare) -> bool:
    """
    Check if user can view a health data share.

    Args:
        user: The user attempting to view
        share: The health data share

    Returns:
        True if user is the athlete, recipient, or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    if has_capability(user, "health.records"):
        return True

    if _owns_medical_profile(user, share.medical_profile):
        return True
    if share.recipient_id == user.pk and share.is_current:
        return True

    return False


def can_contribute_to_health_share(user: object, share: HealthDataShare) -> bool:
    """Recipient may add scoped records (physio session notes) to the share.

    Contribute access requires an active share explicitly granted with
    ``access_level=contribute``; the physio_notes scope alone only grants
    read access to existing notes.
    """
    if not user or not user.is_authenticated:
        return False
    if has_capability(user, "health.records"):
        return True
    if share.recipient_id != user.pk or not share.is_current:
        return False
    return share.access_level == HealthDataShare.AccessLevel.CONTRIBUTE


def can_delete_health_data_share(user: object, share: HealthDataShare) -> bool:
    """
    Check if user can delete a health data share.

    Args:
        user: The user attempting to delete
        share: The health data share

    Returns:
        True if user is the athlete, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    return _owns_medical_profile(user, share.medical_profile)


class MedicalProfileOwnerRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure only the athlete or staff can access medical profiles."""

    def test_func(self) -> bool:
        medical_profile = self.get_object()
        user = self.request.user
        if has_capability(user, "health.records"):
            return True
        return _owns_medical_profile(user, medical_profile)

    def handle_no_permission(self):
        raise PermissionDenied("You do not have permission to access this medical profile")


class HealthRecordOwnerRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure only the athlete or staff can access health records."""

    def test_func(self) -> bool:
        record = self.get_object()
        user = self.request.user
        if has_capability(user, "health.records"):
            return True
        athlete_profile = _record_profile(record)
        return bool(
            athlete_profile
            and hasattr(user, "profile")
            and user.profile == athlete_profile
        )

    def handle_no_permission(self):
        raise PermissionDenied("You do not have permission to access this health record")


class RehabilitationProgramOwnerRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure only the athlete or staff can manage rehabilitation programs."""

    def test_func(self) -> bool:
        program = self.get_object()
        user = self.request.user
        if has_capability(user, "health.records"):
            return True
        return _owns_medical_profile(user, program.medical_profile)

    def handle_no_permission(self):
        raise PermissionDenied("You do not have permission to manage this rehabilitation program")
