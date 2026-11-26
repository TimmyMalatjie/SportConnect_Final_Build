"""Challenges permissions module - access control for challenges."""

from django.contrib.auth.mixins import UserPassesTestMixin
from django.core.exceptions import PermissionDenied
from challenges.models import Challenge, ChallengeTeam, ChallengeParticipation, ChallengeFundraiser


def can_view_challenge(user: object, challenge: Challenge) -> bool:
    """Check if user can view a challenge."""
    if not user or not user.is_authenticated:
        return False
    if user.is_staff:
        return True
    return challenge.status != "draft"


def can_create_challenge(user: object) -> bool:
    """Check if user can create a challenge."""
    if not user or not user.is_authenticated:
        return False
    return user.is_staff


def can_join_challenge(user: object, challenge: Challenge) -> bool:
    """Check if user can join a challenge."""
    if not user or not user.is_authenticated:
        return False
    if not hasattr(user, "profile"):
        return False
    if challenge.status not in ["active", "upcoming"]:
        return False
    return not ChallengeParticipation.objects.filter(
        challenge=challenge, user=user
    ).exists()


def can_manage_challenge(user: object, challenge: Challenge) -> bool:
    """Check if user can manage a challenge."""
    if not user or not user.is_authenticated:
        return False
    return user.is_staff


def can_manage_team(user: object, team: ChallengeTeam) -> bool:
    """Check if user can manage a team."""
    if not user or not user.is_authenticated:
        return False
    if user.is_staff:
        return True
    if not hasattr(user, "profile"):
        return False
    return user == team.challenge.owner


def can_manage_participation(user: object, participation: ChallengeParticipation) -> bool:
    """Check if user can manage participation."""
    if not user or not user.is_authenticated:
        return False
    if user.is_staff:
        return True
    if not hasattr(user, "profile"):
        return False
    return user == participation.user


def can_manage_fundraiser(user: object, fundraiser: ChallengeFundraiser) -> bool:
    """Check if user can manage fundraiser."""
    if not user or not user.is_authenticated:
        return False
    if user.is_staff:
        return True
    if not hasattr(user, "profile"):
        return False
    return user == fundraiser.challenge.owner


class ChallengeParticipantRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure user is challenge participant."""
    def test_func(self) -> bool:
        challenge = self.get_object()
        user = self.request.user
        if user.is_staff:
            return True
        if not hasattr(user, "profile"):
            return False
        return ChallengeParticipation.objects.filter(
            challenge=challenge, user=user, status="joined"
        ).exists()
    def handle_no_permission(self):
        raise PermissionDenied("You must be a challenge participant")


class ChallengeTeamOwnerRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure user is team owner."""
    def test_func(self) -> bool:
        team = self.get_object()
        user = self.request.user
        if user.is_staff:
            return True
        if not hasattr(user, "profile"):
            return False
        return user == team.challenge.owner
    def handle_no_permission(self):
        raise PermissionDenied("You are not the team owner")
