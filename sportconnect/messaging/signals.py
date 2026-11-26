import logging

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from .broadcast import conversation_group_name, message_payload
from .models import Message, MessageAttachment, MessageReaction

logger = logging.getLogger("sportconnect.messaging")


def _group_send(conversation, event):
    layer = get_channel_layer()
    if layer is None:
        return
    try:
        async_to_sync(layer.group_send)(
            conversation_group_name(conversation.public_id), event
        )
    except Exception:  # noqa: BLE001 - never break writes on ws failure
        logger.exception("failed to broadcast message event %s", event.get("type"))


@receiver(post_save, sender=Message)
def broadcast_message(sender, instance, created, **kwargs):
    """Push new messages, edits and deletions to the conversation group."""
    if created:
        if instance.deleted_at is not None:
            return
        event = {"type": "chat.message", "message": message_payload(instance)}
    elif instance.deleted_at is not None:
        event = {
            "type": "message.deleted",
            "message_id": str(instance.public_id),
        }
    elif instance.edited_at is not None:
        event = {
            "type": "message.updated",
            "message": message_payload(instance),
        }
    else:
        return
    _group_send(instance.conversation, event)


def _reactions_payload(message):
    return [
        {
            "emoji": r.emoji,
            "user_id": r.user_id,
            "username": r.user.username if r.user_id else None,
        }
        for r in message.reactions.select_related("user").all()
    ]


@receiver(post_save, sender=MessageReaction)
def broadcast_reaction_added(sender, instance, created, **kwargs):
    _group_send(instance.message.conversation, {
        "type": "message.reaction",
        "message_id": str(instance.message.public_id),
        "reactions": _reactions_payload(instance.message),
    })


@receiver(post_delete, sender=MessageReaction)
def broadcast_reaction_removed(sender, instance, **kwargs):
    message = instance.message
    _group_send(message.conversation, {
        "type": "message.reaction",
        "message_id": str(message.public_id),
        "reactions": _reactions_payload(message),
    })


@receiver(post_save, sender=MessageAttachment)
def broadcast_attachment_added(sender, instance, created, **kwargs):
    """Attachments are added after the message exists — push an update."""
    if not created:
        return
    _group_send(instance.message.conversation, {
        "type": "message.updated",
        "message": message_payload(instance.message),
    })
