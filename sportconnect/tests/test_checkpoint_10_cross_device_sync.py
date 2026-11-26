from django.contrib.auth import get_user_model
from django.test import TestCase

from messaging.models import Conversation, ConversationParticipant, Message
from notifications.models import DeviceToken

User = get_user_model()


class CrossPlatformSyncTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="multidevice", password="pw")

    def test_device_tokens_per_platform(self):
        DeviceToken.objects.create(user=self.user, token="ios-1", platform="ios")
        DeviceToken.objects.create(user=self.user, token="web-1", platform="web")
        self.assertEqual(self.user.device_tokens.count(), 2)

    def test_message_visible_to_all_participants(self):
        other = User.objects.create_user(username="syncother", password="pw")
        convo = Conversation.objects.create(created_by=self.user)
        ConversationParticipant.objects.create(conversation=convo, user=self.user)
        ConversationParticipant.objects.create(conversation=convo, user=other)
        Message.objects.create(conversation=convo, sender=self.user, body="hello")
        self.assertEqual(convo.messages.count(), 1)
        self.assertEqual(convo.participants.count(), 2)
