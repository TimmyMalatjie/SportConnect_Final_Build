from django.contrib.auth import get_user_model
from django.test import TestCase

User = get_user_model()


class UserModelTests(TestCase):
    def test_new_user_defaults_to_athlete_role(self):
        user = User.objects.create_user("sarah", password="pw-12345-test")
        self.assertEqual(user.signup_role, User.SignupRole.ATHLETE)

    def test_str_returns_username(self):
        user = User.objects.create_user("thabo", password="pw-12345-test")
        self.assertEqual(str(user), "thabo")
