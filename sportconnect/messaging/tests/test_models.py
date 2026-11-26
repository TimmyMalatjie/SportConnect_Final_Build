from django.contrib.auth import get_user_model
from django.test import TestCase

from messaging.models import Conversation, ConversationParticipant, Message

User = get_user_model()


class MessagingTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="chatter1", password="pw")
        self.conversation = Conversation.objects.create(created_by=self.user)

    def test_public_id_is_uuid(self):
        self.assertIsNotNone(self.conversation.public_id)

    def test_participant_unique(self):
        ConversationParticipant.objects.create(conversation=self.conversation, user=self.user)
        with self.assertRaises(Exception):
            ConversationParticipant.objects.create(conversation=self.conversation, user=self.user)

    def test_message_soft_delete(self):
        message = Message.objects.create(conversation=self.conversation, sender=self.user, body="hi")
        message.soft_delete()
        self.assertIsNotNone(message.deleted_at)
