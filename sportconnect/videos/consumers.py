import json
import logging

import ujson

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer

from .exceptions import LivestreamStateError, StreamChatRateLimitError
from .models import LiveStream
from .services import post_stream_chat

logger = logging.getLogger("sportconnect.videos")


def stream_chat_group_name(stream_id):
    return f"stream_chat_{stream_id}"


def stream_chat_payload(message):
    return {
        "id": message.pk,
        "author": message.author.username if message.author_id else "unknown",
        "author_id": message.author_id,
        "body": message.body,
        "is_pinned": message.is_pinned,
        "created_at": (
            message.created_at.isoformat() if message.created_at else None
        ),
    }


class StreamChatConsumer(AsyncWebsocketConsumer):
    """WebSocket endpoint for livestream chat.

    URL: ws(s)://<host>/ws/streams/<slug>/chat/
    Inbound JSON: {"type": "message", "body": "..."}
    Outbound JSON: {"type": "chat_message", "message": {...}} or
                   {"type": "history", "messages": [...]} or {"type": "error", ...}
    """

    async def connect(self):
        self.user = self.scope["user"]
        if not self.user.is_authenticated:
            await self.close(code=4001)
            return
        self.stream = await self._get_stream()
        if self.stream is None:
            await self.close(code=4004)
            return
        self.group_name = stream_chat_group_name(self.stream.pk)
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()
        history = await database_sync_to_async(self._history)()
        await self.send(text_data=json.dumps({
            "type": "history",
            "messages": history,
        }))

    async def disconnect(self, close_code):
        group_name = getattr(self, "group_name", None)
        if group_name:
            await self.channel_layer.group_discard(group_name, self.channel_name)

    async def receive(self, text_data=None, bytes_data=None):
        if text_data is None:
            return
        try:
            payload = ujson.loads(text_data)
        except json.JSONDecodeError:
            await self._send_json({"type": "error", "message": "invalid json"})
            return
        if payload.get("type") != "message":
            return
        body = (payload.get("body") or "").strip()
        if not body or len(body) > 2000:
            return
        try:
            message = await database_sync_to_async(self._post)(body)
        except PermissionError as exc:
            await self._send_json({"type": "error", "message": str(exc)})
            return
        except (LivestreamStateError, StreamChatRateLimitError) as exc:
            await self._send_json({"type": "error", "message": exc.message})
            return
        await self.channel_layer.group_send(
            self.group_name,
            {
                "type": "chat.message",
                "message": stream_chat_payload(message),
            },
        )

    def _post(self, body):
        # Only live (or scheduled, for pre-show chat) streams accept chat.
        if self.stream.status not in (
            LiveStream.Status.LIVE,
            LiveStream.Status.SCHEDULED,
        ):
            raise PermissionError("Chat is closed for this stream.")
        if self.stream.visibility == LiveStream.Visibility.PRIVATE:
            is_host = self.user == self.stream.host or self.user.is_staff
            if not is_host:
                raise PermissionError("This stream is private.")
        return post_stream_chat(self.stream, self.user, body)

    def _history(self):
        messages = list(
            self.stream.chat_messages.select_related("author")
            .order_by("-created_at")[:50]
        )
        messages.reverse()
        return [stream_chat_payload(m) for m in messages]

    async def chat_message(self, event):
        await self._send_json({
            "type": "chat_message",
            "message": event["message"],
        })

    async def _send_json(self, payload):
        await self.send(text_data=json.dumps(payload))

    @database_sync_to_async
    def _get_stream(self):
        stream = LiveStream.objects.filter(
            slug=self.scope["url_route"]["kwargs"]["slug"]
        ).first()
        if stream is None:
            return None
        # Anyone who can watch can read chat; posting is checked in _post.
        return stream
