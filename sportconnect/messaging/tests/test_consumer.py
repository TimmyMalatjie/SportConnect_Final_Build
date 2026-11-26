"""WebSocket consumer tests for realtime conversation messaging."""

from asgiref.sync import async_to_sync
from channels.routing import ProtocolTypeRouter, URLRouter
from channels.testing import WebsocketCommunicator
from django.contrib.auth import get_user_model
from django.test import TransactionTestCase

from messaging.routing import websocket_urlpatterns
from messaging.services import get_or_create_direct_conversation

User = get_user_model()


def _app_for(user):
    """ASGI app that injects ``user`` into the websocket scope."""
    inner = ProtocolTypeRouter({"websocket": URLRouter(websocket_urlpatterns)})

    async def app(scope, receive, send):
        scope["user"] = user
        await inner(scope, receive, send)

    return app


class ConversationConsumerTests(TransactionTestCase):
    def setUp(self):
        self.alice = User.objects.create_user(username="ws_alice", password="x")
        self.bob = User.objects.create_user(username="ws_bob", password="x")
        self.eve = User.objects.create_user(username="ws_eve", password="x")
        self.conversation = get_or_create_direct_conversation(self.alice, self.bob)
        self.path = f"/ws/conversations/{self.conversation.public_id}/"

    def _communicator(self, user):
        return WebsocketCommunicator(_app_for(user), self.path)

    def test_participant_receives_own_and_peer_messages(self):
        alice = self._communicator(self.alice)
        bob = self._communicator(self.bob)

        async def recv_message(comm):
            # Presence/typing events may arrive first; drain until a message.
            for _ in range(10):
                msg = await comm.receive_json_from()
                if msg.get("type") == "message":
                    return msg
            raise AssertionError("no message event received")

        async def scenario():
            await alice.connect()
            await bob.connect()
            await alice.send_json_to({"type": "message", "body": "hello bob"})
            # Alice sees her own message broadcast back
            msg = await recv_message(alice)
            assert msg["message"]["body"] == "hello bob"
            # Bob receives it too
            msg = await recv_message(bob)
            assert msg["message"]["body"] == "hello bob"
            await alice.disconnect()
            await bob.disconnect()

        async_to_sync(scenario)()

    def test_non_participant_connection_rejected(self):
        eve = self._communicator(self.eve)

        async def scenario():
            connected, _ = await eve.connect()
            assert not connected

        async_to_sync(scenario)()

    def test_unauthenticated_connection_rejected(self):
        from django.contrib.auth.models import AnonymousUser

        anon = self._communicator(AnonymousUser())

        async def scenario():
            connected, _ = await anon.connect()
            assert not connected

        async_to_sync(scenario)()

    def test_empty_body_gets_no_broadcast(self):
        alice = self._communicator(self.alice)

        async def scenario():
            await alice.connect()
            await alice.send_json_to({"type": "message", "body": "   "})
            await alice.disconnect()

        async_to_sync(scenario)()
        self.assertEqual(self.conversation.messages.count(), 0)

    async def _drain_until(self, comm, wanted, limit=15):
        for _ in range(limit):
            msg = await comm.receive_json_from()
            if msg.get("type") == wanted:
                return msg
        raise AssertionError(f"no {wanted} event received")

    def test_ws_edit_delete_and_react_broadcast(self):
        from messaging.models import Message

        alice = self._communicator(self.alice)
        bob = self._communicator(self.bob)

        async def scenario():
            await alice.connect()
            await bob.connect()
            await alice.send_json_to({"type": "message", "body": "edit me"})
            await self._drain_until(bob, "message")
            await alice.send_json_to({"type": "message", "body": "   "})
            # grab the created message id from alice's own broadcast
            created = await self._drain_until(alice, "message")
            mid = created["message"]["id"]

            await alice.send_json_to(
                {"type": "message.edit", "message_id": mid, "body": "edited!"}
            )
            updated = await self._drain_until(bob, "message_updated")
            assert updated["message"]["body"] == "edited!"
            assert updated["message"]["edited_at"] is not None

            await alice.send_json_to(
                {"type": "message.react", "message_id": mid, "emoji": "👍"}
            )
            reaction = await self._drain_until(bob, "message_reaction")
            assert reaction["message_id"] == mid
            assert reaction["reactions"][0]["emoji"] == "👍"

            await bob.send_json_to(
                {"type": "message.delete", "message_id": mid}
            )
            # Bob is not the sender — expect an error and no delete event.
            err = await bob.receive_json_from()
            assert err.get("type") == "error"

            await alice.send_json_to(
                {"type": "message.delete", "message_id": mid}
            )
            deleted = await self._drain_until(bob, "message_deleted")
            assert deleted["message_id"] == mid
            await alice.disconnect()
            await bob.disconnect()

        async_to_sync(scenario)()
        self.assertEqual(Message.objects.filter(deleted_at__isnull=False).count(), 1)

    def test_ws_read_receipt_broadcast(self):
        alice = self._communicator(self.alice)
        bob = self._communicator(self.bob)

        async def scenario():
            await alice.connect()
            await bob.connect()
            await bob.send_json_to({"type": "message.read"})
            receipt = await self._drain_until(alice, "read")
            assert receipt["user_id"] == self.bob.pk
            await alice.disconnect()
            await bob.disconnect()

        async_to_sync(scenario)()

    def test_ws_edit_rejects_non_sender(self):
        from messaging.services import send_message

        msg = send_message(self.bob, self.conversation, body="bob's msg")
        alice = self._communicator(self.alice)

        async def scenario():
            await alice.connect()
            await alice.send_json_to(
                {
                    "type": "message.edit",
                    "message_id": str(msg.public_id),
                    "body": "hijack",
                }
            )
            err = await self._drain_until(alice, "error")
            assert "own messages" in err.get("message", "")
            await alice.disconnect()

        async_to_sync(scenario)()
        msg.refresh_from_db()
        self.assertEqual(msg.body, "bob's msg")
