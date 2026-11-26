from django.contrib.auth import get_user_model
from django.db.models import Q
from django.utils import timezone

from notifications.services import send_notification

from .models import (
    Conversation,
    ConversationParticipant,
    Message,
    MessageReaction,
    MessageRequest,
)

User = get_user_model()


def create_conversation(kind, created_by, participant_users, title="", **links):
    """Create a conversation and add participants (created_by becomes admin)."""
    conversation = Conversation.objects.create(
        kind=kind, created_by=created_by, title=title, **links
    )
    ConversationParticipant.objects.create(
        conversation=conversation,
        user=created_by,
        role=ConversationParticipant.Role.ADMIN,
    )
    for user in participant_users:
        if user == created_by:
            continue
        ConversationParticipant.objects.get_or_create(
            conversation=conversation, user=user
        )
    return conversation


def get_or_create_direct_conversation(user, other):
    existing = (
        Conversation.objects.filter(kind=Conversation.Kind.DIRECT)
        .filter(participants__user=user, participants__left_at__isnull=True)
        .filter(participants__user=other, participants__left_at__isnull=True)
        .distinct()
        .first()
    )
    if existing:
        return existing
    return create_conversation(
        Conversation.Kind.DIRECT, user, [other]
    )


def send_message(sender, conversation, body="", kind=Message.Kind.TEXT,
                 voice_note=None, shared_object=None):
    """Create a message, set expires_at if conversation has disappearing enabled."""
    from moderation.services import auto_moderate_text
    action, matches = auto_moderate_text(body, scope="message")
    if action == "block":
        raise PermissionError("Message blocked by community safety rules.")
    from django.contrib.contenttypes.models import ContentType
    expires_at = None
    if conversation.disappearing_duration:
        expires_at = timezone.now() + timezone.timedelta(
            seconds=conversation.disappearing_duration
        )
    kwargs = {}
    if shared_object is not None:
        kwargs["shared_content_type"] = ContentType.objects.get_for_model(shared_object)
        kwargs["shared_object_id"] = shared_object.pk
    message = Message.objects.create(
        conversation=conversation,
        sender=sender,
        kind=kind,
        body=body,
        voice_note=voice_note,
        expires_at=expires_at,
        **kwargs,
    )
    conversation.updated_at = timezone.now()
    conversation.save(update_fields=["updated_at"])
    participants = conversation.participants.filter(
        left_at__isnull=True
    ).exclude(user=sender)
    for participant in participants:
        send_notification(
            participant.user,
            "message",
            f"New message from {sender.username}",
            actor=sender,
            content_object=conversation,
        )
    return message


MAX_MESSAGE_ATTACHMENTS = 5


def attach_files_to_message(message, user, files):
    """Store uploaded files as MediaAssets and link them to a message."""
    from media.services import create_media_asset

    for uploaded in list(files)[:MAX_MESSAGE_ATTACHMENTS]:
        asset = create_media_asset(
            user, uploaded, kind="message_attachment"
        )
        if getattr(uploaded, "content_type", ""):
            asset.mime_type = uploaded.content_type
            asset.save(update_fields=["mime_type", "updated_at"])
        message.attachments.create(media=asset)
    return message


def send_voice_note(sender, conversation, audio_file):
    """Send a voice-note message from an uploaded audio file."""
    from media.services import create_media_asset

    asset = create_media_asset(sender, audio_file, kind="voice_note")
    asset.mime_type = getattr(audio_file, "content_type", "") or "audio/webm"
    asset.save(update_fields=["mime_type", "updated_at"])
    return send_message(
        sender, conversation, kind=Message.Kind.VOICE_NOTE, voice_note=asset
    )


def edit_message(sender, message, body):
    """Update a message body. Only the sender may edit their own message."""
    if message.sender_id != sender.pk and not sender.is_staff:
        raise PermissionError("You can only edit your own messages.")
    if message.deleted_at is not None:
        raise PermissionError("Cannot edit a deleted message.")
    message.body = body
    message.edited_at = timezone.now()
    message.save(update_fields=["body", "edited_at", "updated_at"])
    return message


def set_disappearing_messages(conversation, duration_seconds, requesting_user):
    """Set or disable disappearing messages. Only admins/creators may change this."""
    participant = conversation.participants.filter(
        user=requesting_user, left_at__isnull=True
    ).first()
    if participant and participant.role != ConversationParticipant.Role.ADMIN:
        raise PermissionError("Only admins can change disappearing message settings.")
    conversation.disappearing_duration = max(0, duration_seconds)
    conversation.save(update_fields=["disappearing_duration", "updated_at"])
    return conversation


def purge_expired_messages():
    """Soft-delete all messages whose expires_at has passed."""
    now = timezone.now()
    expired = Message.objects.filter(
        expires_at__lte=now, deleted_at__isnull=True
    )
    count = expired.update(deleted_at=now)
    return count


def request_message(sender, recipient, message=""):
    from connections.services import is_blocked

    if sender == recipient or is_blocked(sender, recipient):
        raise PermissionError("Cannot send a message request to this user.")
    request_obj, created = MessageRequest.objects.get_or_create(
        sender=sender, recipient=recipient,
        defaults={"message": message},
    )
    if not created:
        if request_obj.status == MessageRequest.Status.PENDING:
            return request_obj
        request_obj.status = MessageRequest.Status.PENDING
        request_obj.message = message
        request_obj.save(update_fields=["status", "message", "updated_at"])
    send_notification(
        recipient,
        "message",
        f"{sender.username} wants to message you",
        actor=sender,
        content_object=request_obj,
    )
    return request_obj


def can_message_directly(user, other):
    """True when a DM can be opened without a message request.

    Allowed when the users are connected or either follows the other.
    """
    from connections.models import Follow
    from connections.services import are_connected, is_blocked
    from django.contrib.contenttypes.models import ContentType

    if user == other or is_blocked(user, other):
        return False
    if are_connected(user, other):
        return True
    user_ct = ContentType.objects.get_for_model(User)
    return Follow.objects.filter(
        Q(user=other, content_type=user_ct, object_id=user.pk)
        | Q(user=user, content_type=user_ct, object_id=other.pk)
    ).exists()


def leave_conversation(user, conversation):
    """Mark the user's participation as left. Promotes a new admin in groups."""
    participant = conversation.participants.filter(
        user=user, left_at__isnull=True
    ).first()
    if participant is None:
        return None
    was_admin = participant.role == ConversationParticipant.Role.ADMIN
    participant.mark_left()
    if conversation.kind == Conversation.Kind.GROUP and was_admin:
        has_admin = conversation.participants.filter(
            role=ConversationParticipant.Role.ADMIN, left_at__isnull=True
        ).exists()
        if not has_admin:
            heir = conversation.participants.filter(
                left_at__isnull=True
            ).order_by("created_at").first()
            if heir is not None:
                heir.role = ConversationParticipant.Role.ADMIN
                heir.save(update_fields=["role", "updated_at"])
    return participant


def update_group_conversation(conversation, user, title, add_users, remove_users):
    """Rename a group and sync its membership. Admin participants only."""
    participant = conversation.participants.filter(
        user=user, left_at__isnull=True
    ).first()
    if (
        participant is None
        or participant.role != ConversationParticipant.Role.ADMIN
    ):
        raise PermissionError("Only admins can manage this conversation.")
    conversation.title = title
    conversation.save(update_fields=["title", "updated_at"])
    for member in remove_users:
        if member == user:
            continue
        row = conversation.participants.filter(
            user=member, left_at__isnull=True
        ).first()
        if row is not None:
            row.mark_left()
    for member in add_users:
        row, created = ConversationParticipant.objects.get_or_create(
            conversation=conversation, user=member
        )
        if not created and row.left_at is not None:
            row.left_at = None
            row.role = ConversationParticipant.Role.MEMBER
            row.save(update_fields=["left_at", "role", "updated_at"])
    has_admin = conversation.participants.filter(
        role=ConversationParticipant.Role.ADMIN, left_at__isnull=True
    ).exists()
    if not has_admin:
        heir = conversation.participants.filter(
            left_at__isnull=True
        ).order_by("created_at").first()
        if heir is not None:
            heir.role = ConversationParticipant.Role.ADMIN
            heir.save(update_fields=["role", "updated_at"])
    return conversation


def respond_to_message_request(request_obj, accept):
    if accept:
        request_obj.status = MessageRequest.Status.ACCEPTED
        conversation = get_or_create_direct_conversation(
            request_obj.recipient, request_obj.sender
        )
    else:
        request_obj.status = MessageRequest.Status.DECLINED
        conversation = None
    request_obj.save(update_fields=["status", "updated_at"])
    return request_obj, conversation


def get_or_create_event_conversation(event, user):
    """Return the group conversation linked to an event, creating it on first use.

    Only the organizer, staff, or users with a going/interested registration
    may participate.
    """
    from events.models import EventRegistration

    attendee_statuses = [
        EventRegistration.Status.GOING,
        EventRegistration.Status.INTERESTED,
    ]
    is_organizer = user == event.organizer or user.is_staff
    is_attendee = EventRegistration.objects.filter(
        event=event, user=user, status__in=attendee_statuses
    ).exists()
    if not (is_organizer or is_attendee):
        raise PermissionError("Only going attendees can join the event chat.")

    conversation = (
        Conversation.objects.filter(event=event, kind=Conversation.Kind.GROUP)
        .prefetch_related("participants")
        .first()
    )
    if conversation is None:
        member_ids = EventRegistration.objects.filter(
            event=event, status__in=attendee_statuses
        ).values_list("user_id", flat=True)
        member_users = list(User.objects.filter(pk__in=member_ids))
        return create_conversation(
            Conversation.Kind.GROUP,
            event.organizer,
            member_users,
            title=f"{event.title} chat",
            event=event,
        )

    ConversationParticipant.objects.get_or_create(
        conversation=conversation, user=user
    )
    return conversation


def get_or_create_community_conversation(community, user):
    """Return the group conversation linked to a community, creating it on first use.

    Only active members (or the community owner / staff) may participate.
    """
    from communities.models import CommunityMembership

    is_owner = user == community.owner or user.is_staff
    is_member = CommunityMembership.objects.filter(
        community=community,
        user=user,
        status=CommunityMembership.Status.ACTIVE,
    ).exists()
    if not (is_owner or is_member):
        raise PermissionError("Only community members can join the chat.")

    conversation = (
        Conversation.objects.filter(community=community, kind=Conversation.Kind.GROUP)
        .prefetch_related("participants")
        .first()
    )
    if conversation is None:
        member_ids = CommunityMembership.objects.filter(
            community=community, status=CommunityMembership.Status.ACTIVE
        ).values_list("user_id", flat=True)
        member_users = list(User.objects.filter(pk__in=member_ids))
        if community.owner_id and community.owner not in member_users:
            member_users.append(community.owner)
        return create_conversation(
            Conversation.Kind.GROUP,
            community.owner or user,
            member_users,
            title=f"{community.name} chat",
            community=community,
        )

    ConversationParticipant.objects.get_or_create(
        conversation=conversation, user=user
    )
    return conversation


def delete_message(user, message):
    """Soft-delete a message. Sender or staff only; WS and HTTP share this."""
    if message.sender_id != user.pk and not user.is_staff:
        raise PermissionError("You can only delete your own messages.")
    message.soft_delete()
    return message


def mark_conversation_read(participant):
    participant.last_read_at = timezone.now()
    participant.save(update_fields=["last_read_at", "updated_at"])
    _broadcast_read_receipt(participant)
    return participant


def _broadcast_read_receipt(participant):
    """Push a read receipt to the conversation's channel group (best effort)."""
    try:
        from asgiref.sync import async_to_sync
        from channels.layers import get_channel_layer

        from .broadcast import conversation_group_name

        layer = get_channel_layer()
        if layer is None:
            return
        async_to_sync(layer.group_send)(
            conversation_group_name(participant.conversation.public_id),
            {
                "type": "message.read",
                "user_id": participant.user_id,
                "username": participant.user.username,
                "last_read_at": (
                    participant.last_read_at.isoformat()
                    if participant.last_read_at else None
                ),
            },
        )
    except Exception:  # noqa: BLE001 - never break reads on ws failure
        import logging

        logging.getLogger("sportconnect.messaging").exception(
            "failed to broadcast read receipt"
        )


MESSAGE_REACTION_EMOJIS = ("👍", "❤️", "😂", "😮", "😢", "🙏")


def toggle_message_reaction(user, message, emoji):
    """Add or replace the user's reaction on a message; same emoji removes it."""
    if emoji not in MESSAGE_REACTION_EMOJIS:
        raise ValueError("Unsupported reaction emoji.")
    participant = message.conversation.participants.filter(
        user=user, left_at__isnull=True
    ).exists()
    if not participant and not user.is_staff:
        raise PermissionError("You are not a participant in this conversation.")
    existing = MessageReaction.objects.filter(message=message, user=user).first()
    if existing is not None:
        if existing.emoji == emoji:
            existing.delete()
            return None
        existing.emoji = emoji
        existing.save(update_fields=["emoji", "updated_at"])
        return existing
    return MessageReaction.objects.create(message=message, user=user, emoji=emoji)


def set_participant_flags(user, conversation, **flags):
    """Toggle per-user conversation flags: is_pinned, is_muted, is_archived."""
    participant = conversation.participants.filter(
        user=user, left_at__isnull=True
    ).first()
    if participant is None:
        raise PermissionError("You are not a participant in this conversation.")
    update_fields = []
    for field in ("is_pinned", "is_muted", "is_archived"):
        if field in flags:
            setattr(participant, field, bool(flags[field]))
            update_fields.append(field)
    if update_fields:
        update_fields.append("updated_at")
        participant.save(update_fields=update_fields)
    return participant


def set_participant_role(admin_user, conversation, target_user, role):
    """Promote/demote a group member. Admin participants only."""
    if role not in (ConversationParticipant.Role.MEMBER, ConversationParticipant.Role.ADMIN):
        raise ValueError("Invalid role.")
    admin = conversation.participants.filter(
        user=admin_user, left_at__isnull=True,
        role=ConversationParticipant.Role.ADMIN,
    ).first()
    if admin is None and not admin_user.is_staff:
        raise PermissionError("Only admins can change member roles.")
    target = conversation.participants.filter(
        user=target_user, left_at__isnull=True
    ).first()
    if target is None:
        raise PermissionError("Member not found in this conversation.")
    if target_user == conversation.created_by_id and role == ConversationParticipant.Role.MEMBER:
        raise PermissionError("The conversation creator cannot be demoted.")
    target.role = role
    target.save(update_fields=["role", "updated_at"])
    return target


def remove_participant(admin_user, conversation, target_user):
    """Remove a member from a group conversation. Admin participants only."""
    admin = conversation.participants.filter(
        user=admin_user, left_at__isnull=True,
        role=ConversationParticipant.Role.ADMIN,
    ).first()
    if admin is None and not admin_user.is_staff:
        raise PermissionError("Only admins can remove members.")
    if target_user == admin_user:
        raise PermissionError("Use leave to remove yourself.")
    target = conversation.participants.filter(
        user=target_user, left_at__isnull=True
    ).first()
    if target is None:
        raise PermissionError("Member not found in this conversation.")
    target.mark_left()
    return target


def get_call_room_name(conversation):
    return f"sc-call-{conversation.public_id}"


def create_call_token(user, conversation):
    """Return LiveKit connection details for a call in this conversation.

    Raises PermissionError when the user is not an active participant and
    RuntimeError when LiveKit is not configured.
    """
    from videos.providers.livekit import (
        livekit_configured, livekit_settings, mint_access_token,
    )

    participant = conversation.participants.filter(
        user=user, left_at__isnull=True
    ).first()
    if participant is None:
        raise PermissionError("You are not a participant in this conversation.")
    if not livekit_configured():
        raise RuntimeError("Voice/video calls are not configured.")
    room = get_call_room_name(conversation)
    token = mint_access_token(
        identity=f"u{user.pk}",
        name=getattr(user, "display_name", "") or user.get_username(),
        video_grants={
            "room": room,
            "roomJoin": True,
            "canPublish": True,
            "canSubscribe": True,
        },
        ttl=4 * 3600,
    )
    return {
        "url": livekit_settings()["url"],
        "token": token,
        "room": room,
    }
