import json

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

User = get_user_model()


class PaletteSearchTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            "paletteuser", password="pw-12345", first_name="Palette"
        )

    def _get(self, q=""):
        return self.client.get(reverse("core:palette_search"), {"q": q})

    def test_anonymous_redirected_to_login(self):
        response = self._get("feed")
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response["Location"])

    def test_anonymous_no_content_results(self):
        response = self._get("zzzznothing")
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response["Location"])

    def test_authenticated_gets_profile_results(self):
        self.client.force_login(self.user)
        data = json.loads(self._get("paletteuser").content)
        types = {item["type"] for item in data["results"]}
        self.assertIn("profile", types)

    def test_empty_query_returns_empty(self):
        self.client.force_login(self.user)
        data = json.loads(self._get("").content)
        self.assertEqual(data["results"], [])
