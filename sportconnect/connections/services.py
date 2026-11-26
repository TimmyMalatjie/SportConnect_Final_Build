from django.contrib.contenttypes.models import ContentType
from django.db.models import Q

from django.contrib.auth import get_user_model

from notifications.services import send_notification

from .models import Block, Connection, ConnectionRequest, Follow, Mute, MutedKeyword


def follow_target(user, target):
    """Create a Follow for any followable target (user, team, community, hashtag)."""
    content_type = ContentType.objects.get_for_model(target)
    follow, created = Follow.objects.get_or_create(
        user=user, content_type=content_type, object_id=target.pk
    )
    if created and isinstance(target, get_user_model()) and target != user:
        send_notification(
            target, "follow",
            f"{user.username} started following you",
            actor=user,
        )
    return follow


def unfollow_target(user, target):
    content_type = ContentType.objects.get_for_model(target)
    Follow.objects.filter(
        user=user, content_type=content_type, object_id=target.pk
    ).delete()


def are_connected(user, other):
    """True when an accepted Connection exists in either direction."""
    return Connection.objects.filter(
        Q(user=user, partner=other) | Q(user=other, partner=user)
    ).exists()


def is_blocked(user, other):
    """True when either user has blocked the other."""
    return Block.objects.filter(
        Q(blocker=user, blocked=other) | Q(blocker=other, blocked=user)
    ).exists()


def accept_connection_request(request_obj):
    """Accept a ConnectionRequest and create the Connection pair."""
    request_obj.status = ConnectionRequest.Status.ACCEPTED
    request_obj.save(update_fields=["status", "updated_at"])
    pair = [
        {"user": request_obj.sender, "partner": request_obj.recipient},
        {"user": request_obj.recipient, "partner": request_obj.sender},
    ]
    for kwargs in pair:
        Connection.objects.get_or_create(**kwargs)
    send_notification(
        request_obj.sender, "connection",
        f"{request_obj.recipient.username} accepted your connection request",
        actor=request_obj.recipient,
    )
    return request_obj


def decline_connection_request(request_obj):
    request_obj.status = ConnectionRequest.Status.DECLINED
    request_obj.save(update_fields=["status", "updated_at"])
    return request_obj


def send_connection_request(sender, recipient, message=""):
    if sender == recipient or is_blocked(sender, recipient):
        return None
    if are_connected(sender, recipient):
        return None
    request_obj, created = ConnectionRequest.objects.get_or_create(
        sender=sender,
        recipient=recipient,
        defaults={"message": message, "status": ConnectionRequest.Status.PENDING},
    )
    if not created and request_obj.status != ConnectionRequest.Status.PENDING:
        request_obj.status = ConnectionRequest.Status.PENDING
        request_obj.message = message
        request_obj.save(update_fields=["status", "message", "updated_at"])
    if created:
        send_notification(
            recipient, "connection",
            f"{sender.username} sent you a connection request",
            actor=sender, content_object=request_obj,
        )
    return request_obj


def remove_connection(user, other):
    Connection.objects.filter(
        Q(user=user, partner=other) | Q(user=other, partner=user)
    ).delete()


def block_user(blocker, blocked):
    block, _ = Block.objects.get_or_create(blocker=blocker, blocked=blocked)
    remove_connection(blocker, blocked)
    ConnectionRequest.objects.filter(
        Q(sender=blocker, recipient=blocked)
        | Q(sender=blocked, recipient=blocker)
    ).exclude(status=ConnectionRequest.Status.ACCEPTED).delete()
    return block


def unblock_user(blocker, blocked):
    Block.objects.filter(blocker=blocker, blocked=blocked).delete()


def mute_user(user, muted):
    mute, _ = Mute.objects.get_or_create(user=user, muted=muted)
    return mute


def unmute_user(user, muted):
    Mute.objects.filter(user=user, muted=muted).delete()


def muted_keywords_for_user(user):
    """Keywords the user has chosen to hide from their feeds."""
    if user is None or not user.is_authenticated:
        return []
    return list(
        MutedKeyword.objects.filter(user=user).values_list("keyword", flat=True)
    )
