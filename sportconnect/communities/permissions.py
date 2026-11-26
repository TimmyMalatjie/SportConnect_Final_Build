from django.contrib.auth.mixins import UserPassesTestMixin
from django.core.exceptions import PermissionDenied

from communities.models import Community, CommunityMembership, DiscussionThread, DiscussionReply

def can_view_community(user: object, community: Community) -> bool:
    if not user or not user.is_authenticated:
        return False
    if user.is_staff or community.join_policy == Community.JoinPolicy.PUBLIC:
        return True
    return community.memberships.filter(user=user, status=CommunityMembership.Status.ACTIVE).exists()


def can_join_community(user: object, community: Community) -> bool:
    if not user or not user.is_authenticated:
        return False
    return community.join_policy != Community.JoinPolicy.INVITE_ONLY


def is_community_member(user: object, community: Community) -> bool:
    if not user or not user.is_authenticated:
        return False
    return community.memberships.filter(user=user, status=CommunityMembership.Status.ACTIVE).exists()


def can_post_in_community(user: object, community: Community) -> bool:
    if not user or not user.is_authenticated:
        return False
    if user.is_staff:
        return True
    return is_community_member(user, community)


def can_manage_community(user: object, community: Community) -> bool:
    if not user or not user.is_authenticated:
        return False
    if user.is_staff:
        return True
    return community.owner == user


def can_manage_thread(user: object, thread: DiscussionThread) -> bool:
    if not user or not user.is_authenticated:
        return False
    if user.is_staff:
        return True
    return thread.author == user or thread.community.owner == user


def can_manage_reply(user: object, reply: DiscussionReply) -> bool:
    if not user or not user.is_authenticated:
        return False
    if user.is_staff:
        return True
    return reply.author == user


class CommunityMemberRequiredMixin(UserPassesTestMixin):
    def test_func(self) -> bool:
        community = self.get_object()
        user = self.request.user
        if user.is_staff:
            return True
        return community.memberships.filter(user=user, status=CommunityMembership.Status.ACTIVE).exists()

    def handle_no_permission(self):
        raise PermissionDenied("You must be a community member")


class CommunityModeratorRequiredMixin(UserPassesTestMixin):
    def test_func(self) -> bool:
        community = self.get_object()
        user = self.request.user
        if user.is_staff:
            return True
        return community.owner == user

    def handle_no_permission(self):
        raise PermissionDenied("You must be a community moderator")
