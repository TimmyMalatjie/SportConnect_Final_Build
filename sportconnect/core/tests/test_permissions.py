from django.contrib.auth import get_user_model
from django.test import TestCase

from core.permissions import has_capability

User = get_user_model()


class HasCapabilityTests(TestCase):
    def test_anonymous_user_has_no_capabilities(self):
        from django.contrib.auth.models import AnonymousUser

        self.assertFalse(has_capability(AnonymousUser(), "payments.manage"))
        self.assertFalse(has_capability(None, "payments.manage"))

    def test_regular_user_has_no_capabilities(self):
        user = User.objects.create_user(username="regular", password="pw")
        self.assertFalse(has_capability(user, "payments.manage"))
        self.assertFalse(has_capability(user, "moderation.review"))
        self.assertFalse(has_capability(user, "health.records"))
        self.assertFalse(has_capability(user, "privacy.admin"))

    def test_superuser_has_all_capabilities(self):
        user = User.objects.create_superuser(
            username="root", email="root@example.com", password="pw"
        )
        for capability in ("payments.manage", "moderation.review", "health.records", "privacy.admin"):
            self.assertTrue(has_capability(user, capability))

    def test_platform_admin_role_grants_all_capabilities(self):
        user = User.objects.create_user(
            username="admin", password="pw", signup_role=User.SignupRole.PLATFORM_ADMIN
        )
        for capability in ("payments.manage", "moderation.review", "health.records", "privacy.admin"):
            self.assertTrue(has_capability(user, capability))

    def test_moderator_gets_moderation_but_not_payments_or_health(self):
        user = User.objects.create_user(
            username="mod", password="pw", signup_role=User.SignupRole.MODERATOR
        )
        self.assertTrue(has_capability(user, "moderation.review"))
        self.assertFalse(has_capability(user, "payments.manage"))
        self.assertFalse(has_capability(user, "health.records"))

    def test_staff_compatibility_grant_excludes_health_records(self):
        user = User.objects.create_user(username="staffy", password="pw")
        user.is_staff = True
        user.save(update_fields=["is_staff"])
        self.assertTrue(has_capability(user, "payments.manage"))
        self.assertTrue(has_capability(user, "moderation.review"))
        self.assertTrue(has_capability(user, "privacy.admin"))
        self.assertFalse(has_capability(user, "health.records"))

    def test_unknown_capability_is_denied(self):
        staff = User.objects.create_user(username="staff2", password="pw", is_staff=True)
        self.assertFalse(has_capability(staff, "does.not.exist"))
