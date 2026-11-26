from django.utils import timezone

from notifications.services import send_notification

from .models import Community, CommunityAnnouncement, CommunityMembership


def join_community(user, community):
    """Join a community. Public → active immediately; request/invite_only → pending."""
    if community.join_policy == Community.JoinPolicy.PUBLIC:
        status = CommunityMembership.Status.ACTIVE
    else:
        status = CommunityMembership.Status.PENDING
    membership, created = CommunityMembership.objects.get_or_create(
        community=community,
        user=user,
        defaults={"status": status, "joined_on": timezone.localdate()},
    )
    if not created and membership.status in (
        CommunityMembership.Status.LEFT, CommunityMembership.Status.REMOVED
    ):
        membership.status = status
        membership.joined_on = timezone.localdate()
        membership.save(update_fields=["status", "joined_on", "updated_at"])
        created = True
    if created and status == CommunityMembership.Status.ACTIVE:
        community.member_count += 1
        community.save(update_fields=["member_count", "updated_at"])
        if community.owner and community.owner != user:
            send_notification(
                community.owner, "system",
                f"{user.username} joined {community.name}",
                actor=user, content_object=community,
            )
    return membership


def leave_community(user, community):
    membership = CommunityMembership.objects.filter(
        community=community, user=user, status=CommunityMembership.Status.ACTIVE
    ).first()
    if membership:
        membership.status = CommunityMembership.Status.LEFT
        membership.save(update_fields=["status", "updated_at"])
        community.member_count = max(community.member_count - 1, 0)
        community.save(update_fields=["member_count", "updated_at"])
    return membership


def approve_membership(membership):
    """Approve a pending membership request."""
    membership.status = CommunityMembership.Status.ACTIVE
    membership.joined_on = timezone.localdate()
    membership.save(update_fields=["status", "joined_on", "updated_at"])
    membership.community.member_count += 1
    membership.community.save(update_fields=["member_count", "updated_at"])
    send_notification(
        membership.user, "system",
        f"Your request to join {membership.community.name} was approved",
        content_object=membership.community,
    )
    return membership


def remove_member(membership, removed_by):
    """Remove or ban a member (admin/moderator action)."""
    membership.status = CommunityMembership.Status.REMOVED
    membership.save(update_fields=["status", "updated_at"])
    membership.community.member_count = max(membership.community.member_count - 1, 0)
    membership.community.save(update_fields=["member_count", "updated_at"])
    return membership


def ban_member(membership, banned_by):
    """Ban a member; they cannot rejoin without moderator action."""
    membership.status = CommunityMembership.Status.BANNED
    membership.save(update_fields=["status", "updated_at"])
    membership.community.member_count = max(membership.community.member_count - 1, 0)
    membership.community.save(update_fields=["member_count", "updated_at"])
    send_notification(
        membership.user, "system",
        f"You were banned from {membership.community.name}",
        actor=banned_by, content_object=membership.community,
    )
    return membership


def set_member_role(membership, role, changed_by):
    """Change a member's role (admin/moderator/member)."""
    membership.role = role
    membership.save(update_fields=["role", "updated_at"])
    send_notification(
        membership.user, "system",
        f"Your role in {membership.community.name} is now {membership.get_role_display()}",
        actor=changed_by, content_object=membership.community,
    )
    return membership


def post_announcement(community, author, title, body, pin=False):
    """Create and optionally pin a community announcement."""
    ann = CommunityAnnouncement.objects.create(
        community=community,
        author=author,
        title=title,
        body=body,
        is_pinned=pin,
        published_at=timezone.now(),
    )
    # Fan-out notification to active members (capped to avoid N+1 on large communities)
    member_ids = list(
        CommunityMembership.objects.filter(
            community=community, status=CommunityMembership.Status.ACTIVE
        ).exclude(user=author).values_list("user_id", flat=True)[:200]
    )
    from django.contrib.auth import get_user_model
    User = get_user_model()
    for uid in member_ids:
        try:
            send_notification(
                User.objects.get(pk=uid),
                "community_announcement",
                f"{community.name}: {title}",
                actor=author,
                content_object=ann,
            )
        except Exception:
            pass
    return ann


def pin_announcement(announcement, pin=True):
    announcement.is_pinned = pin
    announcement.save(update_fields=["is_pinned", "updated_at"])
    return announcement
