"""
Verification permissions module.

Permission checks for VerificationRequest and VerificationDocument models.
"""

from django.contrib.auth.mixins import UserPassesTestMixin
from django.core.exceptions import PermissionDenied

from accounts.models import User
from verification.models import VerificationRequest, VerificationDocument


def can_view_verification_request(user: object, request: VerificationRequest) -> bool:
    """Check if user can view a verification request (own or staff)."""
    if not user or not user.is_authenticated:
        return False
    if user == request.user or user.is_staff:
        return True
    return False


def can_create_verification_request(user: object) -> bool:
    """Check if user can create a verification request (authenticated only)."""
    if not user or not user.is_authenticated:
        return False
    return True


def can_review_verification_request(user: object) -> bool:
    """Check if user can review verification requests (staff only)."""
    if not user or not user.is_authenticated:
        return False
    return user.is_staff


def can_approve_verification_request(user: object, request: VerificationRequest) -> bool:
    """Check if user can approve a verification request (staff only)."""
    if not user or not user.is_authenticated:
        return False
    if user.is_staff and request.status == "pending":
        return True
    return False


def can_reject_verification_request(user: object, request: VerificationRequest) -> bool:
    """Check if user can reject a verification request (staff only)."""
    if not user or not user.is_authenticated:
        return False
    if user.is_staff and request.status == "pending":
        return True
    return False


def can_view_verification_document(user: object, document: VerificationDocument) -> bool:
    """Check if user can view a verification document (own or staff)."""
    if not user or not user.is_authenticated:
        return False
    if user == document.request.user or user.is_staff:
        return True
    return False


def can_upload_verification_document(user: object, request: VerificationRequest) -> bool:
    """Check if user can upload documents for a request (owner or staff)."""
    if not user or not user.is_authenticated:
        return False
    if user == request.user or user.is_staff:
        return True
    return False


class VerificationRequestOwnerRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure only the user or staff can view verification requests."""
    
    def test_func(self) -> bool:
        verification_request = self.get_object()
        return can_view_verification_request(self.request.user, verification_request)
    
    def handle_no_permission(self):
        raise PermissionDenied("You cannot access this verification request")


class VerificationReviewerRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure only staff can review verification requests."""
    
    def test_func(self) -> bool:
        return can_review_verification_request(self.request.user)
    
    def handle_no_permission(self):
        raise PermissionDenied("Staff access required to review verification requests")


class VerificationDocumentOwnerRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure only the user or staff can view documents."""
    
    def test_func(self) -> bool:
        document = self.get_object()
        return can_view_verification_document(self.request.user, document)
    
    def handle_no_permission(self):
        raise PermissionDenied("You cannot access this verification document")
