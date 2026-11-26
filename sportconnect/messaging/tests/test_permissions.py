from django.contrib.auth import get_user_model
from django.test import TestCase

from messaging.permissions import (
    can_delete_message,
    can_edit_message,
    can_send_message,
    can_view_conversation,
)
from messaging.services import (
    get_or_create_direct_conversation,
    send_message,
)

User = get_user_model()


class MessagingPermissionTests(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user(username="alice", password="x")
        self.bob = User.objects.create_user(username="bob", password="x")
        self.eve = User.objects.create_user(username="eve", password="x")
        self.conversation = get_or_create_direct_conversation(self.alice, self.bob)

    def test_participant_can_view_and_send(self):
        self.assertTrue(can_view_conversation(self.alice, self.conversation))
        self.assertTrue(can_send_message(self.bob, self.conversation))

    def test_non_participant_denied(self):
        self.assertFalse(can_view_conversation(self.eve, self.conversation))
        self.assertFalse(can_send_message(self.eve, self.conversation))

    def test_left_participant_denied(self):
        participant = self.conversation.participants.get(user=self.bob)
        participant.left_at = participant.created_at
        participant.save()
        self.assertFalse(can_view_conversation(self.bob, self.conversation))

    def test_anonymous_denied(self):
        from django.contrib.auth.models import AnonymousUser

        self.assertFalse(can_view_conversation(AnonymousUser(), self.conversation))

    def test_sender_can_edit_own_message_only(self):
        message = send_message(self.alice, self.conversation, body="hi")
        self.assertTrue(can_edit_message(self.alice, message))
        self.assertFalse(can_edit_message(self.bob, message))
        self.assertTrue(can_delete_message(self.alice, message))
        self.assertFalse(can_delete_message(self.bob, message))
