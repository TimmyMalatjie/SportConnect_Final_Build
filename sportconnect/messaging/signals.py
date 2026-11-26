import logging

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db.models.signals import post_save
from django.dispatch import receiver

from .broadcast import conversation_group_name, message_payload
from .models import Message

logger = logging.getLogger("sportconnect.messaging")


@receiver(post_save, sender=Message)
def broadcast_message(sender, instance, created, **kwargs):
    """Push new messages and deletions to the conversation's channel group."""
    layer = get_channel_layer()
    if layer is None:
        return
    if created:
        if instance.deleted_at is not None:
            return
        event = {"type": "chat.message", "message": message_payload(instance)}
    elif instance.deleted_at is not None:
        event = {
            "type": "message.deleted",
            "message_id": str(instance.public_id),
        }
    else:
        return
    try:
        async_to_sync(layer.group_send)(
            conversation_group_name(instance.conversation.public_id),
            event,
        )
    except Exception:  # noqa: BLE001 - never break message writes on ws failure
        logger.exception("failed to broadcast message %s", instance.pk)
