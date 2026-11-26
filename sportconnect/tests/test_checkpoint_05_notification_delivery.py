from django.contrib.auth import get_user_model
from django.test import TestCase

from notifications.models import Notification, NotificationDelivery, NotificationPreference
from notifications.services import send_notification

User = get_user_model()


class NotificationDeliveryTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="notifuser", password="pw")
        self.actor = User.objects.create_user(username="actor1", password="pw")

    def test_send_notification_creates_notification_and_delivery(self):
        n = send_notification(self.user, "mention", "You were mentioned", actor=self.actor)
        self.assertEqual(n.recipient, self.user)
        self.assertEqual(n.actor, self.actor)
        self.assertTrue(NotificationDelivery.objects.filter(notification=n).exists())

    def test_preferences_suppress_disabled_channels(self):
        NotificationPreference.objects.create(user=self.user, in_app_enabled=False)
        n = send_notification(self.user, "system", "Test", channels=["in_app", "email"])
        channels = set(n.deliveries.values_list("channel", flat=True))
        self.assertNotIn("in_app", channels)
        self.assertIn("email", channels)

    def test_mute_all_channels_via_preferences(self):
        NotificationPreference.objects.create(
            user=self.user, in_app_enabled=False, email_enabled=False,
            push_enabled=False,
        )
        n = send_notification(self.user, "system", "Test", channels=["in_app","email","push"])
        self.assertEqual(n.deliveries.count(), 0)

    def test_unread_count_context_processor(self):
        from django.test import RequestFactory
        from notifications.context_processors import unread_notifications
        send_notification(self.user, "system", "A")
        send_notification(self.user, "system", "B")
        request = RequestFactory().get("/")
        request.user = self.user
        self.assertEqual(unread_notifications(request)["unread_notification_count"], 2)
