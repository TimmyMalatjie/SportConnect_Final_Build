import json
import logging

import ujson

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer

from .broadcast import conversation_group_name
from .models import Conversation, Message
from .services import (
    delete_message, edit_message, mark_conversation_read, send_message,
    toggle_message_reaction,
)

logger = logging.getLogger("sportconnect.messaging")


class ConversationConsumer(AsyncWebsocketConsumer):
    """WebSocket endpoint for a single conversation.

    URL: ws(s)://<host>/ws/conversations/<conversation public_id>/
    Inbound JSON: {"type": "message", "body": "..."}
    Outbound JSON: {"type": "message", "message": {...}} or {"type": "error", ...}
    """

    async def connect(self):
        self.user = self.scope["user"]
        if not self.user.is_authenticated:
            await self.close(code=4001)
            return
        self.conversation = await self._get_conversation()
        if self.conversation is None:
            await self.close(code=4003)
            return
        self.group_name = conversation_group_name(self.conversation.public_id)
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()
        await self._broadcast_presence(True)

    async def disconnect(self, close_code):
        await self._broadcast_presence(False)
        group_name = getattr(self, "group_name", None)
        if group_name:
            await self.channel_layer.group_discard(group_name, self.channel_name)

    async def _broadcast_presence(self, online):
        group_name = getattr(self, "group_name", None)
        user = getattr(self, "user", None)
        if not group_name or user is None or not user.is_authenticated:
            return
        await self.channel_layer.group_send(
            group_name,
            {
                "type": "presence.update",
                "user_id": user.pk,
                "username": user.username,
                "online": online,
            },
        )

    async def receive(self, text_data=None, bytes_data=None):
        if text_data is None:
            return
        try:
            payload = ujson.loads(text_data)
        except json.JSONDecodeError:
            await self._send_json({"type": "error", "message": "invalid json"})
            return
        msg_type = payload.get("type")
        if msg_type == "typing":
            await self.channel_layer.group_send(
                self.group_name,
                {
                    "type": "user.typing",
                    "user_id": self.user.pk,
                    "username": self.user.username,
                },
            )
            return
        if msg_type == "message.read":
            try:
                await database_sync_to_async(self._mark_read)()
            except PermissionError as exc:
                await self._send_json({"type": "error", "message": str(exc)})
            return
        if msg_type in ("message.edit", "message.delete", "message.react"):
            await self._handle_message_action(msg_type, payload)
            return
        if msg_type != "message":
            return
        body = (payload.get("body") or "").strip()
        if not body:
            return
        try:
            await database_sync_to_async(self._send)(body)
        except PermissionError as exc:
            await self._send_json({"type": "error", "message": str(exc)})

    async def _handle_message_action(self, msg_type, payload):
        message_id = payload.get("message_id") or payload.get("id")
        try:
            result = await database_sync_to_async(self._message_action)(
                msg_type, message_id, payload
            )
        except PermissionError as exc:
            await self._send_json({"type": "error", "message": str(exc)})
            return
        except (ValueError, Message.DoesNotExist):
            await self._send_json({"type": "error", "message": "message not found"})
            return
        if result == "not_found":
            await self._send_json({"type": "error", "message": "message not found"})

    def _message_action(self, msg_type, message_id, payload):
        """Sync DB work for edit/delete/react; broadcast happens via signals."""
        message = Message.objects.filter(
            public_id=message_id, conversation=self.conversation
        ).first()
        if message is None:
            return "not_found"
        if msg_type == "message.edit":
            body = (payload.get("body") or "").strip()
            if not body:
                raise ValueError("empty body")
            edit_message(self.user, message, body)
        elif msg_type == "message.delete":
            delete_message(self.user, message)
        elif msg_type == "message.react":
            toggle_message_reaction(self.user, message, payload.get("emoji", ""))
        return "ok"

    def _mark_read(self):
        participant = self.conversation.participants.filter(
            user=self.user, left_at__isnull=True
        ).first()
        if participant is None:
            raise PermissionError("not a participant")
        mark_conversation_read(participant)

    def _send(self, body):
        # Broadcast happens via the post_save signal on Message.
        return send_message(self.user, self.conversation, body=body)

    async def _send_json(self, payload):
        await self.send(text_data=json.dumps(payload))

    async def chat_message(self, event):
        await self._send_json({"type": "message", "message": event["message"]})

    async def message_deleted(self, event):
        await self._send_json({
            "type": "message_deleted",
            "message_id": event.get("message_id"),
        })

    async def message_updated(self, event):
        await self._send_json({
            "type": "message_updated",
            "message": event.get("message"),
        })

    async def message_reaction(self, event):
        await self._send_json({
            "type": "message_reaction",
            "message_id": event.get("message_id"),
            "reactions": event.get("reactions", []),
        })

    async def message_read(self, event):
        await self._send_json({
            "type": "read",
            "user_id": event.get("user_id"),
            "username": event.get("username"),
            "last_read_at": event.get("last_read_at"),
        })

    async def user_typing(self, event):
        await self._send_json({
            "type": "typing",
            "user_id": event.get("user_id"),
            "username": event.get("username"),
        })

    async def presence_update(self, event):
        await self._send_json({
            "type": "presence",
            "user_id": event.get("user_id"),
            "username": event.get("username"),
            "online": event.get("online", False),
        })

    @database_sync_to_async
    def _get_conversation(self):
        conversation = Conversation.objects.filter(
            public_id=self.scope["url_route"]["kwargs"]["public_id"]
        ).first()
        if conversation is None:
            return None
        is_participant = conversation.participants.filter(
            user=self.user, left_at__isnull=True
        ).exists()
        if not (is_participant or self.user.is_staff):
            return None
        return conversation
