import json

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

User = get_user_model()


class ApiV2JwtTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="v2user", password="pw", email="v2@example.com"
        )
        self.client = APIClient()

    def _token(self, username="v2user", password="pw"):
        response = self.client.post(
            reverse("api:v2_token_obtain"),
            {"username": username, "password": password},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()

    def _auth(self, token):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    def test_obtain_token_returns_access_and_refresh(self):
        payload = self._token()
        self.assertIn("access", payload)
        self.assertIn("refresh", payload)

    def test_obtain_token_rejects_bad_credentials(self):
        response = self.client.post(
            reverse("api:v2_token_obtain"),
            {"username": "v2user", "password": "wrong"},
            format="json",
        )
        self.assertEqual(response.status_code, 401)

    def test_refresh_token(self):
        payload = self._token()
        response = self.client.post(
            reverse("api:v2_token_refresh"),
            {"refresh": payload["refresh"]},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("access", response.json())

    def test_me_requires_auth(self):
        response = self.client.get(reverse("api:v2_me"))
        self.assertEqual(response.status_code, 401)

    def test_me_with_jwt(self):
        self._auth(self._token()["access"])
        response = self.client.get(reverse("api:v2_me"))
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["username"], "v2user")
        self.assertEqual(data["email"], "v2@example.com")
        self.assertEqual(data["signup_role"], "athlete")

    def test_posts_create_and_list(self):
        self._auth(self._token()["access"])
        create = self.client.post(
            reverse("api:v2_posts"),
            {"body": "Morning run complete", "post_type": "progress"},
            format="json",
        )
        self.assertEqual(create.status_code, 201, create.content)
        self.assertEqual(create.json()["author"], "v2user")

        listing = self.client.get(reverse("api:v2_posts"))
        self.assertEqual(listing.status_code, 200)
        results = listing.json()["results"]
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["body"], "Morning run complete")

    def test_posts_create_rejects_empty_body(self):
        self._auth(self._token()["access"])
        response = self.client.post(
            reverse("api:v2_posts"), {"body": "  "}, format="json"
        )
        self.assertEqual(response.status_code, 400)

    def test_feed_returns_items(self):
        self._auth(self._token()["access"])
        response = self.client.get(reverse("api:v2_feed"), {"limit": 5})
        self.assertEqual(response.status_code, 200, response.content)
        payload = response.json()
        self.assertIn("results", payload)
        self.assertLessEqual(len(payload["results"]), 5)

    def test_notifications_list_and_mark_all_read(self):
        from notifications.models import Notification

        Notification.objects.create(
            recipient=self.user, kind=Notification.Kind.SYSTEM,
            title="Hello", body="World",
        )
        self._auth(self._token()["access"])
        listing = self.client.get(reverse("api:v2_notifications"))
        self.assertEqual(listing.status_code, 200)
        data = listing.json()
        self.assertEqual(data["unread_count"], 1)
        self.assertEqual(data["results"][0]["title"], "Hello")

        marked = self.client.post(reverse("api:v2_notifications_read_all"))
        self.assertEqual(marked.status_code, 200)
        self.assertEqual(marked.json()["marked_read"], 1)

        after = self.client.get(
            reverse("api:v2_notifications"), {"unread": "1"}
        )
        self.assertEqual(after.json()["unread_count"], 0)

    def test_expired_or_garbage_token_rejected(self):
        self.client.credentials(HTTP_AUTHORIZATION="Bearer not-a-jwt")
        response = self.client.get(reverse("api:v2_me"))
        self.assertEqual(response.status_code, 401)
