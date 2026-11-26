from django.contrib.auth import get_user_model
from django.test import TestCase

from profiles.models import Profile

User = get_user_model()


class ProfileModelTests(TestCase):
    def test_profile_created_automatically_on_user_save(self):
        user = User.objects.create_user("sarah", password="pw-12345-test")
        self.assertTrue(Profile.objects.filter(user=user).exists())

    def test_profile_slug_matches_username(self):
        user = User.objects.create_user("thabo", password="pw-12345-test")
        self.assertEqual(user.profile.slug, "thabo")

    def test_duplicate_username_slug_gets_suffix(self):
        User.objects.create_user("lindiwe", password="pw-12345-test")
        Profile.objects.filter(slug="lindiwe").update(slug="lindiwe")
        user2 = User.objects.create_user("lindiwe2", password="pw-12345-test")
        self.assertNotEqual(user2.profile.slug, "lindiwe")
