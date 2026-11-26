from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase

from privacy.models import (
    AuditLogEntry,
    ConsentRecord,
    DataDeletionRequest,
    DataExportRequest,
    LegalAcceptance,
    LegalDocument,
    ParentalConsent,
    PrivacySetting,
)
from privacy.services import record_audit_event

User = get_user_model()


class PrivacySettingTests(TestCase):
    def test_privacy_setting_defaults_to_public(self):
        user = User.objects.create_user(username="priv1", password="pw")
        setting = PrivacySetting.objects.create(user=user)
        self.assertEqual(setting.visibility, "public")
        self.assertFalse(setting.allow_health_data_sharing)

    def test_one_setting_per_user(self):
        user = User.objects.create_user(username="priv2", password="pw")
        PrivacySetting.objects.create(user=user)
        with self.assertRaises(Exception):
            PrivacySetting.objects.create(user=user)


class ConsentRecordTests(TestCase):
    def test_consent_record_stores_type_and_grant(self):
        user = User.objects.create_user(username="consent1", password="pw")
        record = ConsentRecord.objects.create(
            user=user, consent_type="marketing", is_granted=False, version="1.0"
        )
        self.assertFalse(record.is_granted)


class ParentalConsentTests(TestCase):
    def test_parental_consent_date_only(self):
        minor = User.objects.create_user(username="minor1", password="pw")
        consent = ParentalConsent.objects.create(
            user=minor, guardian_name="Parent One", consented_on=date(2026, 1, 15)
        )
        self.assertEqual(consent.consented_on, date(2026, 1, 15))


class LegalAcceptanceTests(TestCase):
    def test_acceptance_unique_per_user_per_document(self):
        user = User.objects.create_user(username="legal1", password="pw")
        doc = LegalDocument.objects.create(
            title="Terms of Service", slug="terms", version="1.0", body="..."
        )
        LegalAcceptance.objects.create(user=user, document=doc)
        with self.assertRaises(Exception):
            LegalAcceptance.objects.create(user=user, document=doc)


class DataRequestTests(TestCase):
    def test_export_request_default_status_pending(self):
        user = User.objects.create_user(username="export1", password="pw")
        request = DataExportRequest.objects.create(user=user)
        self.assertEqual(request.status, "pending")

    def test_deletion_request_default_status_pending(self):
        user = User.objects.create_user(username="delete1", password="pw")
        request = DataDeletionRequest.objects.create(user=user)
        self.assertEqual(request.status, "pending")


class AuditLogEntryTests(TestCase):
    def test_record_audit_event_creates_entry(self):
        actor = User.objects.create_user(username="auditor1", password="pw")
        entry = record_audit_event(actor, "view_medical_record", metadata={"reason": "treatment"})
        self.assertEqual(entry.action, "view_medical_record")
        self.assertEqual(entry.actor, actor)
        self.assertEqual(entry.metadata["reason"], "treatment")

    def test_record_audit_event_with_target(self):
        actor = User.objects.create_user(username="auditor2", password="pw")
        target = LegalDocument.objects.create(
            title="Privacy Policy", slug="privacy", version="1.0", body="..."
        )
        entry = record_audit_event(actor, "publish_document", target=target)
        self.assertEqual(entry.target, target)
        self.assertIsInstance(entry, AuditLogEntry)
