"""Organizations permissions module - access control for organizations."""

from django.contrib.auth.mixins import UserPassesTestMixin
from django.core.exceptions import PermissionDenied
from organizations.models import Organization, OrganizationMembership


def can_view_organization(user: object, org: Organization) -> bool:
    """Check if user can view organization."""
    if not user or not user.is_authenticated:
        return False
    if user.is_staff:
        return True
    return True  # Organizations are public


def can_manage_organization(user: object, org: Organization) -> bool:
    """Check if user can manage organization."""
    if not user or not user.is_authenticated:
        return False
    if user.is_staff:
        return True
    if not hasattr(user, "profile"):
        return False
    membership = OrganizationMembership.objects.filter(
        organization=org, user=user
    ).first()
    return membership and membership.role in ["admin", "owner"]


def can_join_organization(user: object, org: Organization) -> bool:
    """Check if user can join organization."""
    if not user or not user.is_authenticated:
        return False
    if not hasattr(user, "profile"):
        return False
    return not OrganizationMembership.objects.filter(
        organization=org, user=user
    ).exists()


class OrganizationManagerRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure user can manage organization."""
    def test_func(self) -> bool:
        org = self.get_object()
        user = self.request.user
        if user.is_staff:
            return True
        if not hasattr(user, "profile"):
            return False
        membership = OrganizationMembership.objects.filter(
            organization=org, user=user
        ).first()
        return membership and membership.role in ["admin", "owner"]
    def handle_no_permission(self):
        raise PermissionDenied("You do not have permission to manage this organization")
