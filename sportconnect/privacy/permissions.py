"""
Privacy permissions module.

Permission checks for privacy, consent, and audit-related models.
"""

from django.contrib.auth.mixins import UserPassesTestMixin
from django.core.exceptions import PermissionDenied

from accounts.models import User
from privacy.models import (
    PrivacySetting, ConsentRecord, ParentalConsent,
    LegalDocument, LegalAcceptance, DataExportRequest, DataDeletionRequest, AuditLogEntry
)


def can_manage_privacy_settings(user: object, target_user: User) -> bool:
    """Check if user can manage privacy settings (own or staff)."""
    if not user or not user.is_authenticated:
        return False
    if user == target_user or user.is_staff:
        return True
    return False


def can_view_privacy_setting(user: object, target_user: User) -> bool:
    """Check if user can view privacy settings (own or staff)."""
    if not user or not user.is_authenticated:
        return False
    if user == target_user or user.is_staff:
        return True
    return False


def can_manage_consent_records(user: object, target_user: User) -> bool:
    """Check if user can manage consent records (own or staff)."""
    if not user or not user.is_authenticated:
        return False
    if user == target_user or user.is_staff:
        return True
    return False


def can_view_parental_consent(user: object, consent: ParentalConsent) -> bool:
    """Check if user can view parental consent (own or staff)."""
    if not user or not user.is_authenticated:
        return False
    if user == consent.user or user.is_staff:
        return True
    return False


def can_request_data_export(user: object) -> bool:
    """Check if user can request data export (authenticated only)."""
    if not user or not user.is_authenticated:
        return False
    return True


def can_view_data_export_request(user: object, request_obj: DataExportRequest) -> bool:
    """Check if user can view a data export request (own or staff)."""
    if not user or not user.is_authenticated:
        return False
    if user == request_obj.user or user.is_staff:
        return True
    return False


def can_request_data_deletion(user: object) -> bool:
    """Check if user can request data deletion (authenticated only)."""
    if not user or not user.is_authenticated:
        return False
    return True


def can_view_data_deletion_request(user: object, request_obj: DataDeletionRequest) -> bool:
    """Check if user can view a data deletion request (own or staff)."""
    if not user or not user.is_authenticated:
        return False
    if user == request_obj.user or user.is_staff:
        return True
    return False


def can_manage_data_export_requests(user: object) -> bool:
    """Check if user can manage data export requests (staff only)."""
    if not user or not user.is_authenticated:
        return False
    return user.is_staff


def can_manage_data_deletion_requests(user: object) -> bool:
    """Check if user can manage data deletion requests (staff only)."""
    if not user or not user.is_authenticated:
        return False
    return user.is_staff


def can_view_audit_log(user: object) -> bool:
    """Check if user can view audit logs (staff only)."""
    if not user or not user.is_authenticated:
        return False
    return user.is_staff


class PrivacySettingsOwnerRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure only the user or staff can manage privacy settings."""
    
    def test_func(self) -> bool:
        privacy_setting = self.get_object()
        return can_manage_privacy_settings(self.request.user, privacy_setting.user)
    
    def handle_no_permission(self):
        raise PermissionDenied("You cannot access these privacy settings")


class DataExportRequestOwnerRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure only the user or staff can view export requests."""
    
    def test_func(self) -> bool:
        export_request = self.get_object()
        return can_view_data_export_request(self.request.user, export_request)
    
    def handle_no_permission(self):
        raise PermissionDenied("You cannot access this data export request")


class DataDeletionRequestOwnerRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure only the user or staff can view deletion requests."""
    
    def test_func(self) -> bool:
        deletion_request = self.get_object()
        return can_view_data_deletion_request(self.request.user, deletion_request)
    
    def handle_no_permission(self):
        raise PermissionDenied("You cannot access this data deletion request")


class AuditLogStaffRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure only staff can view audit logs."""
    
    def test_func(self) -> bool:
        return can_view_audit_log(self.request.user)
    
    def handle_no_permission(self):
        raise PermissionDenied("Staff access required to view audit logs")
