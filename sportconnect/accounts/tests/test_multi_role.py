from django.contrib.auth import get_user_model
from django.test import TestCase

from accounts.services import grant_role, revoke_role

User = get_user_model()


def make_user(username, role="athlete"):
    return User.objects.create_user(
        username=username, password="pw", signup_role=role
    )


class UserRoleTests(TestCase):
    def test_signup_role_creates_matching_group(self):
        user = make_user("athlete1", role="athlete")
        self.assertIn("athlete", user.roles)
        self.assertTrue(user.has_role("athlete"))

    def test_has_role_false_for_other_role(self):
        user = make_user("athlete2", role="athlete")
        self.assertFalse(user.has_role("coach"))

    def test_grant_role_adds_without_removing_primary(self):
        user = make_user("multi1", role="athlete")
        grant_role(user, "coach")
        user.refresh_from_db()
        self.assertTrue(user.has_role("athlete"))
        self.assertTrue(user.has_role("coach"))
        self.assertEqual(user.signup_role, "athlete")

    def test_grant_role_is_idempotent(self):
        user = make_user("multi2", role="athlete")
        grant_role(user, "coach")
        grant_role(user, "coach")
        self.assertEqual(user.groups.filter(name="coach").count(), 1)

    def test_revoke_role_removes_access(self):
        user = make_user("multi3", role="athlete")
        grant_role(user, "coach")
        revoke_role(user, "coach")
        user.refresh_from_db()
        self.assertFalse(user.has_role("coach"))
        self.assertTrue(user.has_role("athlete"))

    def test_cannot_revoke_primary_signup_role(self):
        user = make_user("multi4", role="athlete")
        with self.assertRaises(ValueError):
            revoke_role(user, "athlete")

    def test_grant_role_rejects_unknown_role(self):
        user = make_user("multi5", role="athlete")
        with self.assertRaises(ValueError):
            grant_role(user, "not_a_role")

    def test_anonymous_has_no_role_helper(self):
        # AnonymousUser is not our User model; callers must getattr-guard.
        from django.contrib.auth.models import AnonymousUser

        self.assertFalse(getattr(AnonymousUser(), "has_role", lambda *a: False)("athlete"))


class SignupRoleChangeTests(TestCase):
    def test_changing_signup_role_adds_new_group_keeps_old(self):
        user = make_user("switcher", role="athlete")
        user.signup_role = "coach"
        user.save()
        user.refresh_from_db()
        self.assertTrue(user.has_role("coach"))
        self.assertTrue(user.has_role("athlete"))
