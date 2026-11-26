"""Organizations services module - business logic for organizations."""

from django.db import transaction
from organizations.models import Organization, OrganizationMembership
from profiles.models import Profile


@transaction.atomic
def create_organization(name: str, description: str = "", logo=None, website: str = "") -> Organization:
    """Create a new organization."""
    org = Organization.objects.create(
        name=name,
        description=description,
        logo=logo,
        website=website,
    )
    return org


@transaction.atomic
def add_member_to_organization(org: Organization, profile: Profile, role: str = "member") -> OrganizationMembership:
    """Add a member to an organization."""
    membership, created = OrganizationMembership.objects.get_or_create(
        organization=org,
        user=profile.user,
        defaults={"role": role, "status": "active"},
    )
    return membership


@transaction.atomic
def remove_member_from_organization(org: Organization, profile: Profile):
    """Remove a member from an organization."""
    OrganizationMembership.objects.filter(organization=org, user=profile.user).delete()


@transaction.atomic
def update_member_role(membership: OrganizationMembership, new_role: str) -> OrganizationMembership:
    """Update a member's role in organization."""
    membership.role = new_role
    membership.save()
    return membership
