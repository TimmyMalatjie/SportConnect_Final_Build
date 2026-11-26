from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from messaging.models import Conversation, Message
from messaging.selectors import search_messages
from messaging.services import (
    create_conversation,
    purge_expired_messages,
    send_message,
)

User = get_user_model()


class MessageSearchTests(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user(username="alice", password="x")
        self.bob = User.objects.create_user(username="bob", password="x")
        self.eve = User.objects.create_user(username="eve", password="x")
        self.conv = create_conversation(
            Conversation.Kind.DIRECT, self.alice, [self.bob]
        )
        send_message(self.alice, self.conv, body="hello there friend")
        send_message(self.bob, self.conv, body="see you at the track")

    def test_finds_own_conversation_messages(self):
        results = list(search_messages(self.alice, "track"))
        self.assertEqual(len(results), 1)
        self.assertIn("track", results[0].body)

    def test_excludes_other_users_conversations(self):
        results = list(search_messages(self.eve, "track"))
        self.assertEqual(results, [])

    def test_empty_query_returns_none(self):
        self.assertEqual(list(search_messages(self.alice, "  ")), [])


class PurgeExpiredMessagesTests(TestCase):
    def test_expired_messages_soft_deleted(self):
        alice = User.objects.create_user(username="a", password="x")
        bob = User.objects.create_user(username="b", password="x")
        conv = create_conversation(Conversation.Kind.DIRECT, alice, [bob])
        message = send_message(alice, conv, body="secret")
        Message.objects.filter(pk=message.pk).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )
        count = purge_expired_messages()
        self.assertEqual(count, 1)
        message.refresh_from_db()
        self.assertIsNotNone(message.deleted_at)

    def test_unexpired_messages_untouched(self):
        alice = User.objects.create_user(username="a2", password="x")
        bob = User.objects.create_user(username="b2", password="x")
        conv = create_conversation(Conversation.Kind.DIRECT, alice, [bob])
        message = send_message(alice, conv, body="still here")
        purge_expired_messages()
        message.refresh_from_db()
        self.assertIsNone(message.deleted_at)
