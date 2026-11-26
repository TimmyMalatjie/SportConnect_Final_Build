from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from coaching.models import ClientMilestone, ClientNote, CoachingRelationship

User = get_user_model()


class CoachingChildObjectTests(TestCase):
    def setUp(self):
        self.coach = User.objects.create_user(username="coach", password="pw")
        self.client_user = User.objects.create_user(username="client", password="pw")
        self.outsider = User.objects.create_user(username="outsider", password="pw")
        self.rel = CoachingRelationship.objects.create(
            coach=self.coach, client=self.client_user
        )
        self.note = ClientNote.objects.create(
            relationship=self.rel, author=self.coach, body="First session notes"
        )
        self.milestone = ClientMilestone.objects.create(
            relationship=self.rel, title="Run 5k"
        )

    def test_coach_can_edit_and_delete_note(self):
        self.client.force_login(self.coach)
        response = self.client.post(
            reverse(
                "coaching:clientnote_update",
                kwargs={"pk": self.rel.pk, "note_id": self.note.pk},
            ),
            {"body": "Updated notes", "is_private": "on"},
        )
        self.assertEqual(response.status_code, 302)
        self.note.refresh_from_db()
        self.assertEqual(self.note.body, "Updated notes")

        response = self.client.post(
            reverse(
                "coaching:clientnote_delete",
                kwargs={"pk": self.rel.pk, "note_id": self.note.pk},
            )
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(ClientNote.objects.filter(pk=self.note.pk).exists())

    def test_coach_can_toggle_milestone(self):
        self.client.force_login(self.coach)
        response = self.client.post(
            reverse(
                "coaching:clientmilestone_toggle",
                kwargs={"pk": self.rel.pk, "mid_id": self.milestone.pk},
            )
        )
        self.assertEqual(response.status_code, 302)
        self.milestone.refresh_from_db()
        self.assertTrue(self.milestone.achieved)
        self.assertIsNotNone(self.milestone.achieved_on)

        self.client.post(
            reverse(
                "coaching:clientmilestone_toggle",
                kwargs={"pk": self.rel.pk, "mid_id": self.milestone.pk},
            )
        )
        self.milestone.refresh_from_db()
        self.assertFalse(self.milestone.achieved)
        self.assertIsNone(self.milestone.achieved_on)

    def test_outsider_cannot_manage_children(self):
        self.client.force_login(self.outsider)
        # Outsider cannot even see the relationship detail (queryset scoped),
        # but child endpoints must still deny.
        response = self.client.post(
            reverse(
                "coaching:clientnote_delete",
                kwargs={"pk": self.rel.pk, "note_id": self.note.pk},
            )
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(ClientNote.objects.filter(pk=self.note.pk).exists())
