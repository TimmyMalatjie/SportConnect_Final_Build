from django.db import models
from django.utils import timezone

from notifications.services import send_notification

from .models import AttendanceRecord, Team, TeamMembership


def add_member(team, user, role=TeamMembership.Role.PLAYER, actor=None, status=None):
    if status is None:
        status = TeamMembership.Status.ACTIVE
    membership, created = TeamMembership.objects.get_or_create(
        team=team,
        user=user,
        defaults={
            "status": status,
            "role": role,
            "joined_on": timezone.localdate() if status == TeamMembership.Status.ACTIVE else None,
        },
    )
    if not created and membership.status != TeamMembership.Status.ACTIVE and status == TeamMembership.Status.ACTIVE:
        membership.status = TeamMembership.Status.ACTIVE
        if membership.joined_on is None:
            membership.joined_on = timezone.localdate()
        membership.save(update_fields=["status", "joined_on", "updated_at"])
        Team.objects.filter(pk=team.pk).update(
            member_count=models.F("member_count") + 1
        )
        team.refresh_from_db(fields=["member_count"])
        created = True
    elif created and status == TeamMembership.Status.ACTIVE:
        Team.objects.filter(pk=team.pk).update(
            member_count=models.F("member_count") + 1
        )
        team.refresh_from_db(fields=["member_count"])
    if created and status == TeamMembership.Status.ACTIVE:
        manager = getattr(team, "manager", None)
        if actor and actor != user:
            send_notification(
                user,
                "team",
                f"{actor.username} added you to {team.name}",
                actor=actor,
                content_object=team,
            )
        elif manager and manager != user:
            send_notification(
                manager,
                "team",
                f"{user.username} joined {team.name}",
                actor=user,
                content_object=team,
            )
        _add_member_to_team_chat(team, user, actor=actor)
    return membership


def get_or_create_team_conversation(team):
    """Group chat for a team; created lazily on first member join."""
    from messaging.models import Conversation
    from messaging.services import create_conversation

    conversation = team.conversations.filter(
        kind=Conversation.Kind.GROUP
    ).first()
    if conversation is None:
        users = [
            m.user
            for m in team.memberships.filter(
                status=TeamMembership.Status.ACTIVE
            ).select_related("user")
        ]
        if team.manager and team.manager not in users:
            users.append(team.manager)
        if not users:
            return None
        conversation = create_conversation(
            Conversation.Kind.GROUP,
            team.manager or users[0],
            users,
            title=f"{team.name} chat",
            team=team,
        )
    return conversation


def _add_member_to_team_chat(team, user, actor=None):
    from messaging.models import ConversationParticipant

    conversation = get_or_create_team_conversation(team)
    if conversation is None:
        return
    participant, created = ConversationParticipant.objects.get_or_create(
        conversation=conversation, user=user
    )
    if not created and participant.left_at is not None:
        participant.left_at = None
        participant.save(update_fields=["left_at", "updated_at"])


def _remove_member_from_team_chat(team, user):
    from messaging.models import Conversation, ConversationParticipant

    conversation = team.conversations.filter(
        kind=Conversation.Kind.GROUP
    ).first()
    if conversation is None:
        return
    participant = ConversationParticipant.objects.filter(
        conversation=conversation, user=user
    ).first()
    if participant and participant.left_at is None:
        participant.mark_left()


def join_team(user, team):
    """User-initiated join. Public teams activate immediately; others become pending."""
    from core.models import VisibilityModel

    if team.visibility == VisibilityModel.Visibility.PUBLIC:
        return add_member(team, user, status=TeamMembership.Status.ACTIVE)
    membership, _ = TeamMembership.objects.get_or_create(
        team=team,
        user=user,
        defaults={"status": TeamMembership.Status.PENDING},
    )
    if membership.status == TeamMembership.Status.LEFT:
        membership.status = TeamMembership.Status.PENDING
        membership.save(update_fields=["status", "updated_at"])
    manager = getattr(team, "manager", None)
    if manager and manager != user:
        send_notification(
            manager,
            "team",
            f"{user.username} requested to join {team.name}",
            actor=user,
            content_object=team,
        )
    return membership


def revoke_membership(membership, status, actor=None):
    """Move a membership to LEFT, REMOVED or BANNED, keeping member_count
    and the team chat in sync. This is the only place roster places end."""
    if status not in {
        TeamMembership.Status.LEFT,
        TeamMembership.Status.REMOVED,
        TeamMembership.Status.BANNED,
    }:
        raise ValueError(f"Invalid revocation status: {status}")
    was_active = membership.status == TeamMembership.Status.ACTIVE
    membership.status = status
    membership.save(update_fields=["status", "updated_at"])
    if was_active:
        Team.objects.filter(pk=membership.team_id).update(
            member_count=models.F("member_count") - 1
        )
        _remove_member_from_team_chat(membership.team, membership.user)
    if actor and actor != membership.user:
        send_notification(
            membership.user,
            "team",
            f"Your membership in {membership.team.name} was updated to {membership.get_status_display().lower()}.",
            actor=actor,
            content_object=membership.team,
        )
    return membership


def remove_member(membership, actor=None):
    return revoke_membership(
        membership, TeamMembership.Status.LEFT, actor=actor
    )


def leave_team(user, team):
    membership = TeamMembership.objects.filter(team=team, user=user).first()
    if membership and membership.status in {TeamMembership.Status.ACTIVE, TeamMembership.Status.PENDING}:
        remove_member(membership, actor=user)
    return membership


def record_attendance(session, user, status):
    record, _ = AttendanceRecord.objects.update_or_create(
        session=session,
        user=user,
        defaults={"status": status},
    )
    return record


def record_attendance_bulk(session, entries):
    """entries: iterable of (user, status)."""
    records = []
    for user, status in entries:
        records.append(record_attendance(session, user, status))
    return records
