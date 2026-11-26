from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from moderation.models import Appeal, ModerationCase, Report
from moderation.services import open_case, submit_report
from messaging.models import Conversation, ConversationParticipant

User = get_user_model()


class AppealAuthorizationTests(TestCase):
    def setUp(self):
        self.reporter = User.objects.create_user(username="v_reporter", password="x")
        self.target = User.objects.create_user(username="v_target", password="x")
        self.stranger = User.objects.create_user(username="v_stranger", password="x")
        self.conversation = Conversation.objects.create(
            created_by=self.target, kind=Conversation.Kind.DIRECT
        )
        ConversationParticipant.objects.create(
            conversation=self.conversation, user=self.target
        )
        report = submit_report(
            self.reporter, self.conversation, Report.Reason.SPAM
        )
        self.case = open_case([report])
        self.case.status = ModerationCase.Status.ACTIONED
        self.case.save(update_fields=["status"])
        self.appeal_url = reverse(
            "moderation:appeal_create", kwargs={"case_id": self.case.pk}
        )

    def test_subject_can_submit_appeal(self):
        self.client.force_login(self.target)
        response = self.client.post(self.appeal_url, {"body": "This was a mistake."})
        self.assertRedirects(response, reverse("moderation:appeal_list"))
        self.assertTrue(
            Appeal.objects.filter(
                user=self.target, moderation_case=self.case
            ).exists()
        )

    def test_unrelated_user_cannot_appeal(self):
        self.client.force_login(self.stranger)
        response = self.client.post(self.appeal_url, {"body": "Not my case."})
        self.assertRedirects(response, reverse("moderation:appeal_list"))
        self.assertFalse(Appeal.objects.exists())

    def test_reporter_cannot_appeal_on_behalf_of_subject(self):
        self.client.force_login(self.reporter)
        response = self.client.post(self.appeal_url, {"body": "Appeal for them."})
        self.assertRedirects(response, reverse("moderation:appeal_list"))
        self.assertFalse(Appeal.objects.exists())

    def test_duplicate_appeal_is_blocked(self):
        Appeal.objects.create(
            user=self.target, moderation_case=self.case, body="first"
        )
        self.client.force_login(self.target)
        self.client.post(self.appeal_url, {"body": "second"})
        self.assertEqual(
            Appeal.objects.filter(moderation_case=self.case).count(), 1
        )
