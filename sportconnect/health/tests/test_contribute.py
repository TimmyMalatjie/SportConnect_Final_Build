from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from health.models import (
    HealthDataShare, MedicalProfile, PhysioSessionNote,
)
from health.services import (
    add_shared_physio_note, get_or_create_medical_profile, share_health_data,
)
from privacy.models import AuditLogEntry

User = get_user_model()


class SharedContributeTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="athlete", password="pw")
        self.physio = User.objects.create_user(username="physio", password="pw")
        self.other = User.objects.create_user(username="other", password="pw")
        self.medical_profile = get_or_create_medical_profile(self.owner)
        self.share = share_health_data(
            self.medical_profile,
            self.physio,
            purpose="Physiotherapy",
            data_scope={"physio_notes": True, "profile": True},
        )

    def test_view_only_share_cannot_contribute(self):
        view_share = share_health_data(
            self.medical_profile,
            self.other,
            purpose="Checkup",
            data_scope={"physio_notes": True},
        )
        with self.assertRaises(Exception):
            add_shared_physio_note(
                view_share, self.other, date.today(), "should fail"
            )

    def test_contribute_share_adds_note_to_owner_profile(self):
        self.share.access_level = HealthDataShare.AccessLevel.CONTRIBUTE
        self.share.save(update_fields=["access_level"])
        note = add_shared_physio_note(
            self.share, self.physio, date(2026, 1, 10), "Knee mobility improving"
        )
        self.assertEqual(note.medical_profile, self.medical_profile)
        self.assertEqual(note.author, self.physio)
        # Note appears in the owner's own health log.
        self.assertIn(
            note, self.medical_profile.physio_session_notes.all()
        )
        # Contribution is audit-logged.
        self.assertTrue(
            AuditLogEntry.objects.filter(
                action="health.shared_note_added", object_id=note.pk
            ).exists()
        )

    def test_contribute_view_shows_note_form_and_posts(self):
        self.share.access_level = HealthDataShare.AccessLevel.CONTRIBUTE
        self.share.save(update_fields=["access_level"])
        self.client.force_login(self.physio)
        url = reverse("health:shared_note_create", args=[self.share.pk])
        response = self.client.post(
            url,
            {"session_on": "2026-01-11", "notes": "Shoulder release done"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            PhysioSessionNote.objects.filter(
                medical_profile=self.medical_profile,
                author=self.physio,
            ).count(),
            1,
        )

    def test_note_delete_by_author_and_owner_only(self):
        self.share.access_level = HealthDataShare.AccessLevel.CONTRIBUTE
        self.share.save(update_fields=["access_level"])
        note = add_shared_physio_note(
            self.share, self.physio, date.today(), "temp note"
        )
        # A third party cannot delete via the view (404/redirect — share
        # lookup is scoped to recipient so 'other' gets 404).
        self.client.force_login(self.other)
        response = self.client.post(
            reverse(
                "health:shared_note_delete",
                args=[self.share.pk, note.pk],
            )
        )
        self.assertEqual(response.status_code, 404)
        self.assertTrue(PhysioSessionNote.objects.filter(pk=note.pk).exists())
        # Author can delete.
        self.client.force_login(self.physio)
        response = self.client.post(
            reverse(
                "health:shared_note_delete",
                args=[self.share.pk, note.pk],
            )
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(PhysioSessionNote.objects.filter(pk=note.pk).exists())
