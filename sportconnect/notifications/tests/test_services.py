from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone

from notifications.models import (
    DeviceToken,
    Notification,
    NotificationDelivery,
    NotificationDigest,
    NotificationPreference,
)
from notifications.services import (
    deliver_pending_deliveries,
    send_expo_push,
    send_fcm_push,
    send_notification,
    send_notification_digests,
)

User = get_user_model()


class SendNotificationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="notifuser", email="n@example.com", password="x"
        )

    def test_creates_notification_and_in_app_delivery(self):
        notification = send_notification(
            self.user, Notification.Kind.SYSTEM, "Hello", "Body"
        )
        self.assertEqual(notification.recipient, self.user)
        self.assertTrue(
            NotificationDelivery.objects.filter(
                notification=notification,
                channel=Notification.Channel.IN_APP,
                status=NotificationDelivery.Status.PENDING,
            ).exists()
        )

    def _pref(self):
        return NotificationPreference.objects.get_or_create(user=self.user)[0]

    def test_muted_kind_skips_deliveries(self):
        pref = self._pref()
        pref.muted_kinds = [Notification.Kind.SYSTEM]
        pref.save()
        notification = send_notification(
            self.user, Notification.Kind.SYSTEM, "Muted"
        )
        self.assertFalse(
            NotificationDelivery.objects.filter(notification=notification).exists()
        )

    def test_channel_preferences_filter_deliveries(self):
        pref = self._pref()
        pref.in_app_enabled = False
        pref.save()
        notification = send_notification(
            self.user, Notification.Kind.SYSTEM, "No in-app",
            channels=["in_app", "email"],
        )
        channels = set(
            NotificationDelivery.objects.filter(
                notification=notification
            ).values_list("channel", flat=True)
        )
        self.assertEqual(channels, {Notification.Channel.EMAIL})

    def test_quiet_hours_suppress_email_and_push(self):
        pref = self._pref()
        now = timezone.localtime()
        pref.quiet_hours_start = (now - timedelta(hours=1)).time()
        pref.quiet_hours_end = (now + timedelta(hours=1)).time()
        pref.save()
        notification = send_notification(
            self.user, Notification.Kind.SYSTEM, "Quiet",
            channels=["in_app", "email", "push"],
        )
        channels = set(
            NotificationDelivery.objects.filter(
                notification=notification
            ).values_list("channel", flat=True)
        )
        self.assertEqual(channels, {Notification.Channel.IN_APP})

    def test_all_kinds_can_be_muted(self):
        pref = self._pref()
        pref.muted_kinds = [kind.value for kind in Notification.Kind]
        pref.save()
        for kind in Notification.Kind:
            notification = send_notification(
                self.user, kind, f"Muted {kind}"
            )
            self.assertFalse(
                NotificationDelivery.objects.filter(
                    notification=notification
                ).exists()
            )


class SendNotificationDigestsTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="digestuser", email="dg@example.com", password="x"
        )
        Notification.objects.create(
            recipient=self.user, kind=Notification.Kind.SYSTEM, title="Hi"
        )

    def _pref(self):
        return NotificationPreference.objects.get_or_create(user=self.user)[0]

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_digest_sent_daily_by_default(self):
        from django.core import mail

        count = send_notification_digests()
        self.assertEqual(count, 1)
        self.assertEqual(len(mail.outbox), 1)
        digest = NotificationDigest.objects.get(user=self.user)
        self.assertEqual(digest.frequency, NotificationDigest.Frequency.DAILY)

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_digest_respects_opt_out(self):
        from django.core import mail

        pref = self._pref()
        pref.digest_enabled = False
        pref.save()
        count = send_notification_digests()
        self.assertEqual(count, 0)
        self.assertEqual(len(mail.outbox), 0)

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_digest_respects_email_disabled(self):
        from django.core import mail

        pref = self._pref()
        pref.email_enabled = False
        pref.save()
        count = send_notification_digests()
        self.assertEqual(count, 0)
        self.assertEqual(len(mail.outbox), 0)

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_digest_not_resent_within_period(self):
        from django.core import mail

        send_notification_digests()
        send_notification_digests()
        self.assertEqual(len(mail.outbox), 1)

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_weekly_digest_covers_seven_days(self):
        from django.core import mail

        old_notification = Notification.objects.create(
            recipient=self.user, kind=Notification.Kind.SYSTEM, title="Old"
        )
        Notification.objects.filter(pk=old_notification.pk).update(
            created_at=timezone.now() - timedelta(days=3)
        )
        pref = self._pref()
        pref.digest_frequency = NotificationDigest.Frequency.WEEKLY
        pref.save()
        send_notification_digests()
        digest = NotificationDigest.objects.get(user=self.user)
        self.assertEqual(digest.frequency, NotificationDigest.Frequency.WEEKLY)
        self.assertIn("Old", mail.outbox[0].body)


class DeliverPendingDeliveriesTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="deliveruser", email="d@example.com", password="x"
        )

    def _delivery(self, channel):
        notification = Notification.objects.create(
            recipient=self.user, kind=Notification.Kind.SYSTEM, title="T"
        )
        return NotificationDelivery.objects.create(
            notification=notification, channel=channel
        )

    def test_in_app_delivery_marked_sent(self):
        delivery = self._delivery(Notification.Channel.IN_APP)
        result = deliver_pending_deliveries()
        delivery.refresh_from_db()
        self.assertEqual(delivery.status, NotificationDelivery.Status.SENT)
        self.assertEqual(result["sent"], 1)

    def test_push_delivery_skipped_without_provider(self):
        delivery = self._delivery(Notification.Channel.PUSH)
        with override_settings(PUSH_PROVIDER=""):
            deliver_pending_deliveries()
        delivery.refresh_from_db()
        self.assertEqual(delivery.status, NotificationDelivery.Status.SKIPPED)

    @override_settings(PUSH_PROVIDER="expo")
    @patch("notifications.services.requests.post")
    def test_push_delivery_sent_via_expo(self, mock_post):
        DeviceToken.objects.create(
            user=self.user, token="ExponentPushToken[abc]", platform="ios"
        )
        mock_post.return_value.status_code = 200
        mock_post.return_value.json.return_value = {
            "data": [{"status": "ok"}]
        }
        mock_post.return_value.raise_for_status = lambda: None
        delivery = self._delivery(Notification.Channel.PUSH)
        deliver_pending_deliveries()
        delivery.refresh_from_db()
        self.assertEqual(delivery.status, NotificationDelivery.Status.SENT)
        mock_post.assert_called_once()
        self.assertIn("exp.host", mock_post.call_args[0][0])

    @override_settings(PUSH_PROVIDER="expo")
    def test_expo_push_false_without_tokens(self):
        notification = Notification.objects.create(
            recipient=self.user, kind=Notification.Kind.SYSTEM, title="T"
        )
        self.assertFalse(send_expo_push(self.user, notification))


class FcmPushTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="fcmuser", email="fcm@example.com", password="x"
        )
        self.notification = Notification.objects.create(
            recipient=self.user, kind=Notification.Kind.SYSTEM,
            title="Match soon", body="Your game starts at 18:00",
        )

    def test_fcm_unconfigured_returns_false(self):
        with override_settings(FCM_PROJECT_ID="", FCM_ACCESS_TOKEN=""):
            self.assertFalse(send_fcm_push(self.user, self.notification))

    @override_settings(FCM_PROJECT_ID="", FCM_ACCESS_TOKEN="tok")
    def test_fcm_false_without_device_tokens(self):
        self.assertFalse(send_fcm_push(self.user, self.notification))

    @override_settings(
        FCM_PROJECT_ID="sportconnect-app", FCM_ACCESS_TOKEN="tok"
    )
    @patch("notifications.services.requests.post")
    def test_fcm_sends_per_device_token(self, mock_post):
        DeviceToken.objects.create(
            user=self.user, token="fcm-token-1", platform="android"
        )
        DeviceToken.objects.create(
            user=self.user, token="fcm-token-2", platform="ios"
        )
        DeviceToken.objects.create(
            user=self.user, token="web-token", platform="web"
        )
        mock_post.return_value.status_code = 200
        mock_post.return_value.json.return_value = {"name": "projects/x/messages/1"}
        self.assertTrue(send_fcm_push(self.user, self.notification))
        self.assertEqual(mock_post.call_count, 2)
        url = mock_post.call_args[0][0]
        self.assertIn("fcm.googleapis.com/v1/projects/sportconnect-app", url)
        body = mock_post.call_args.kwargs["json"]
        self.assertEqual(body["message"]["notification"]["title"], "Match soon")

    @override_settings(
        FCM_PROJECT_ID="sportconnect-app", FCM_ACCESS_TOKEN="tok"
    )
    @patch("notifications.services.requests.post")
    def test_fcm_api_failure_returns_false(self, mock_post):
        DeviceToken.objects.create(
            user=self.user, token="fcm-token-1", platform="android"
        )
        mock_post.return_value.status_code = 403
        mock_post.return_value.text = "forbidden"
        self.assertFalse(send_fcm_push(self.user, self.notification))
