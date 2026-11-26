from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.test import TestCase

from moderation.models import (
    BannedIdentifier, ModerationAction, ModerationCase, Report, Suspension,
)
from moderation.middleware import SuspensionCheckMiddleware
from posts.models import Post

User = get_user_model()


class ModerationWorkflowTests(TestCase):
    def setUp(self):
        self.moderator = User.objects.create_user(username="mod1", password="pw")
        self.author = User.objects.create_user(username="badactor", password="pw")
        self.post = Post.objects.create(author=self.author, body="spam", post_type="progress")

    def test_report_links_to_content_via_generic_fk(self):
        ct = ContentType.objects.get_for_model(self.post)
        report = Report.objects.create(
            reporter=self.moderator, content_type=ct,
            object_id=self.post.pk, reason="spam",
        )
        self.assertEqual(report.target, self.post)

    def test_case_action_audit_trail(self):
        case = ModerationCase.objects.create(subject_user=self.author, assigned_to=self.moderator)
        action = ModerationAction.objects.create(
            case=case, moderator=self.moderator, action="warn",
            reason="first offence",
        )
        self.assertEqual(case.actions.count(), 1)
        self.assertEqual(action.action, "warn")

    def test_suspension_blocks_request_via_middleware(self):
        from django.test import RequestFactory
        from django.contrib.auth.models import AnonymousUser
        from django.utils import timezone
        Suspension.objects.create(
            user=self.author, reason="spam", issued_by=self.moderator,
            starts_at=timezone.now() - timezone.timedelta(hours=1),
        )
        request = RequestFactory().get("/posts/")
        request.user = self.author
        mw = SuspensionCheckMiddleware(lambda r: "allowed")
        response = mw(request)
        self.assertEqual(response.status_code, 403)

    def test_banned_identifier_unique(self):
        BannedIdentifier.objects.create(kind="email", value="bad@example.com")
        with self.assertRaises(Exception):
            BannedIdentifier.objects.create(kind="email", value="bad@example.com")
