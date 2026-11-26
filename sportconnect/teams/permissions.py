"""Teams permissions module - access control for teams."""

from django.contrib.auth.mixins import UserPassesTestMixin
from django.core.exceptions import PermissionDenied
from teams.models import Team, TeamMembership


def can_view_team(user: object, team: Team) -> bool:
    """Check if user can view a team."""
    if not user or not user.is_authenticated:
        return False
    if user.is_staff:
        return True
    return True  # Teams are generally public


def can_manage_team(user: object, team: Team) -> bool:
    """Check if user can manage a team."""
    if not user or not user.is_authenticated:
        return False
    if user.is_staff:
        return True
    if not hasattr(user, "profile"):
        return False
    membership = TeamMembership.objects.filter(team=team, user=user).first()
    return membership and membership.role in ["coach", "manager", "admin"]


def can_join_team(user: object, team: Team) -> bool:
    """Check if user can join a team."""
    if not user or not user.is_authenticated:
        return False
    if not hasattr(user, "profile"):
        return False
    return not TeamMembership.objects.filter(team=team, user=user).exists()


def can_manage_membership(user: object, membership: TeamMembership) -> bool:
    """Check if user can manage team membership."""
    if not user or not user.is_authenticated:
        return False
    if user.is_staff:
        return True
    if not hasattr(user, "profile"):
        return False
    user_membership = TeamMembership.objects.filter(
        team=membership.team, user=user
    ).first()
    return user_membership and user_membership.role in ["coach", "manager", "admin"]


class TeamMemberRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure user is team member."""
    def test_func(self) -> bool:
        team = self.get_object()
        user = self.request.user
        if user.is_staff:
            return True
        if not hasattr(user, "profile"):
            return False
        return TeamMembership.objects.filter(team=team, user=user, status="active").exists()
    def handle_no_permission(self):
        raise PermissionDenied("You must be a team member")


class TeamManagerRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure user is team manager."""
    def test_func(self) -> bool:
        team = self.get_object()
        user = self.request.user
        if user.is_staff:
            return True
        if not hasattr(user, "profile"):
            return False
        membership = TeamMembership.objects.filter(team=team, user=user).first()
        return membership and membership.role in ["coach", "manager", "admin"]
    def handle_no_permission(self):
        raise PermissionDenied("You do not have permission to manage this team")
