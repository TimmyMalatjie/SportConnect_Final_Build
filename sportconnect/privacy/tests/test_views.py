from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from privacy.models import PrivacySetting

User = get_user_model()


class PrivacySettingViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("privacy-owner", password="pw-12345-test")
        cls.other_user = User.objects.create_user(
            "privacy-other", password="pw-12345-test"
        )

    def test_settings_page_shows_current_values_and_privacy_tools(self):
        PrivacySetting.objects.create(
            user=self.user,
            visibility="private",
            allow_messages=False,
            show_online_status=False,
            allow_health_data_sharing=False,
        )
        self.client.force_login(self.user)

        response = self.client.get(reverse("privacy:privacysetting_list"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Private")
        self.assertContains(response, "Review your consent records")
        self.assertContains(response, reverse("privacy:privacysetting_update"))

    def test_user_can_update_only_their_own_settings(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("privacy:privacysetting_update"),
            {
                "visibility": "private",
                "allow_messages": "on",
                "show_online_status": "",
                "allow_health_data_sharing": "",
            },
        )

        self.assertRedirects(response, reverse("privacy:privacysetting_list"))
        setting = PrivacySetting.objects.get(user=self.user)
        self.assertEqual(setting.visibility, "private")
        self.assertTrue(setting.allow_messages)
        self.assertFalse(setting.show_online_status)
        self.assertFalse(setting.allow_health_data_sharing)
        self.assertFalse(PrivacySetting.objects.filter(user=self.other_user).exists())

    def test_settings_are_created_for_current_user_on_first_visit(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("privacy:privacysetting_list"))

        self.assertEqual(response.status_code, 200)
        setting = PrivacySetting.objects.get(user=self.user)
        self.assertEqual(setting.visibility, PrivacySetting._meta.get_field("visibility").default)

    def test_settings_require_login(self):
        response = self.client.get(reverse("privacy:privacysetting_list"))

        self.assertRedirects(
            response,
            f"{reverse('accounts:login')}?next={reverse('privacy:privacysetting_list')}",
            fetch_redirect_response=False,
        )
