from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from health.models import HealthDataShare, MedicalProfile
from health.services import (
    get_or_create_medical_profile,
    revoke_health_data_share,
    share_health_data,
)
from privacy.models import AuditLogEntry

User = get_user_model()


class HealthServiceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="health_u", password="x")
        self.recipient = User.objects.create_user(username="health_r", password="x")

    def test_get_or_create_medical_profile_idempotent(self):
        mp1 = get_or_create_medical_profile(self.user)
        mp2 = get_or_create_medical_profile(self.user)
        self.assertEqual(mp1.pk, mp2.pk)
        self.assertIsInstance(mp1, MedicalProfile)

    def test_share_health_data_creates_active_share_and_audit(self):
        mp = get_or_create_medical_profile(self.user)
        share = share_health_data(
            mp, self.recipient, purpose="physio_review",
            data_scope={"injuries": True},
        )
        self.assertTrue(share.is_active)
        self.assertEqual(share.recipient, self.recipient)
        self.assertTrue(
            AuditLogEntry.objects.filter(action="health.share_created").exists()
        )

    def test_revoke_share_deactivates_and_audits(self):
        mp = get_or_create_medical_profile(self.user)
        share = share_health_data(mp, self.recipient, purpose="checkup")
        revoke_health_data_share(share, self.user)
        share.refresh_from_db()
        self.assertFalse(share.is_active)
        self.assertTrue(
            AuditLogEntry.objects.filter(action="health.share_revoked").exists()
        )

    def test_share_with_expiry(self):
        mp = get_or_create_medical_profile(self.user)
        expires = timezone.localdate() + timedelta(days=30)
        share = share_health_data(
            mp, self.recipient, purpose="temp", expires_on=expires
        )
        self.assertEqual(share.expires_on, expires)


class SharedProfileSectionTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="sec_owner", password="x")
        self.recipient = User.objects.create_user(username="sec_recipient", password="x")
        from health.services import get_or_create_medical_profile
        from health.models import InjuryRecord, Medication

        self.mp = get_or_create_medical_profile(self.user)
        InjuryRecord.objects.create(
            medical_profile=self.mp, title="Knee", severity="moderate"
        )
        Medication.objects.create(
            medical_profile=self.mp, name="Ibuprofen"
        )
        self.share = HealthDataShare.objects.create(
            medical_profile=self.mp,
            recipient=self.recipient,
            purpose="test",
            data_scope={"injuries": True},
        )

    def test_scope_limits_sections(self):
        from health.services import shared_profile_sections

        sections = shared_profile_sections(self.share)
        self.assertIn("injuries", sections)
        self.assertNotIn("medications", sections)
        self.assertNotIn("profile", sections)

    def test_empty_scope_shows_nothing(self):
        from health.services import shared_profile_sections

        self.share.data_scope = {}
        sections = shared_profile_sections(self.share)
        self.assertEqual(sections, {})


class HealthAccessLogTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="log_owner", password="x")
        self.other = User.objects.create_user(username="log_other", password="x")

    def test_access_log_includes_external_views_only(self):
        from health.services import (
            get_or_create_medical_profile,
            health_access_log_for,
            log_health_access,
        )

        mp = get_or_create_medical_profile(self.user)
        log_health_access(self.user, mp, "health.profile_viewed")
        log_health_access(self.other, mp, "health.profile_viewed")
        entries = health_access_log_for(self.user)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0].actor, self.other)

    def test_access_log_ignores_unrelated_targets(self):
        from health.services import health_access_log_for, log_health_access

        log_health_access(self.other, self.other, "health.profile_viewed")
        self.assertEqual(health_access_log_for(self.user), [])
