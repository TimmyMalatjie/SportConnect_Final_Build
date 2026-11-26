from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from wearables.models import WearableConnection


User = get_user_model()


class WearableConnectionViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="wearable_owner", password="pw")
        self.connection = WearableConnection.objects.create(
            user=self.user,
            provider=WearableConnection.Provider.STRAVA,
            external_id="strava-1",
            access_token="access-secret",
            refresh_token="refresh-secret",
        )

    def test_connection_list_renders_connect_and_sync_actions(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("wearables:wearableconnection_list"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse("wearables:wearable_connect"))
        self.assertContains(
            response,
            reverse("wearables:wearable_sync", kwargs={"pk": self.connection.pk}),
        )
        self.assertNotContains(response, "access-secret")
        self.assertTemplateUsed(response, "layouts/dashboard.html")

    def test_owner_can_connect_and_disconnect_device(self):
        self.client.force_login(self.user)
        connect_response = self.client.post(
            reverse("wearables:wearable_connect"),
            {"provider": WearableConnection.Provider.GARMIN},
        )
        self.assertRedirects(
            connect_response, reverse("wearables:wearableconnection_list")
        )
        self.assertTrue(
            WearableConnection.objects.filter(
                user=self.user,
                provider=WearableConnection.Provider.GARMIN,
                status=WearableConnection.Status.CONNECTED,
            ).exists()
        )

        disconnect_response = self.client.post(
            reverse(
                "wearables:wearable_disconnect", kwargs={"pk": self.connection.pk}
            )
        )
        self.assertRedirects(
            disconnect_response, reverse("wearables:wearableconnection_list")
        )
        self.connection.refresh_from_db()
        self.assertEqual(
            self.connection.status, WearableConnection.Status.DISCONNECTED
        )
        self.assertEqual(self.connection.access_token, "")
        self.assertEqual(self.connection.refresh_token, "")
        self.assertIsNone(self.connection.token_expires_at)

    def test_connection_actions_require_post_and_owner(self):
        self.client.force_login(self.user)
        get_response = self.client.get(
            reverse(
                "wearables:wearable_disconnect", kwargs={"pk": self.connection.pk}
            )
        )
        self.assertEqual(get_response.status_code, 405)

        other_user = User.objects.create_user(username="other_wearable", password="pw")
        self.client.force_login(other_user)
        detail_response = self.client.get(
            reverse(
                "wearables:wearableconnection_detail",
                kwargs={"pk": self.connection.pk},
            )
        )
        disconnect_response = self.client.post(
            reverse(
                "wearables:wearable_disconnect", kwargs={"pk": self.connection.pk}
            )
        )
        self.assertEqual(detail_response.status_code, 404)
        self.assertEqual(disconnect_response.status_code, 404)

    def test_invalid_provider_is_reported_without_creating_connection(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("wearables:wearable_connect"), {"provider": "unknown-provider"}
        )

        self.assertRedirects(response, reverse("wearables:wearableconnection_list"))
        self.assertEqual(
            WearableConnection.objects.filter(user=self.user).count(), 1
        )
