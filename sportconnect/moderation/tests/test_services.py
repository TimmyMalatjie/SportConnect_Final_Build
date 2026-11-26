from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from messaging.models import Conversation, ConversationParticipant, Message
from moderation.models import ContentFilterRule, Report
from posts.models import Post
from moderation.services import (
    apply_action,
    auto_moderate_text,
    dismiss_case,
    lift_suspension,
    open_case,
    resolve_case,
    reverse_case_enforcement,
    submit_report,
    suspend_user,
)

User = get_user_model()


class ModerationServiceTests(TestCase):
    def setUp(self):
        self.reporter = User.objects.create_user(username="mod_reporter", password="x")
        self.moderator = User.objects.create_user(
            username="mod_mod", password="x", is_staff=True
        )
        self.target_user = User.objects.create_user(username="mod_target", password="x")
        self.conversation = Conversation.objects.create(
            created_by=self.target_user, kind=Conversation.Kind.DIRECT
        )
        ConversationParticipant.objects.create(
            conversation=self.conversation, user=self.target_user
        )

    def test_submit_report_creates_open_report(self):
        report = submit_report(
            self.reporter, self.conversation, Report.Reason.SPAM, "details"
        )
        self.assertEqual(report.status, Report.Status.OPEN)
        self.assertEqual(report.target, self.conversation)

    def test_content_filter_block_wins_over_flag(self):
        ContentFilterRule.objects.create(
            pattern=r"\bbadword\b", action=ContentFilterRule.Action.FLAG
        )
        ContentFilterRule.objects.create(
            pattern=r"\bbadword\b", action=ContentFilterRule.Action.BLOCK
        )
        action, matches = auto_moderate_text("this has badword in it")
        self.assertEqual(action, "block")
        self.assertEqual(len(matches), 2)

    def test_content_filter_scope_is_respected(self):
        ContentFilterRule.objects.create(
            pattern=r"secret", action=ContentFilterRule.Action.BLOCK, scope="dm"
        )
        self.assertEqual(auto_moderate_text("a secret", scope="post")[0], "allow")
        self.assertEqual(auto_moderate_text("a secret", scope="dm")[0], "block")

    def test_clean_text_allowed(self):
        action, matches = auto_moderate_text("perfectly fine message")
        self.assertEqual(action, "allow")
        self.assertEqual(matches, [])

    def test_case_lifecycle_open_apply_resolve(self):
        report = submit_report(
            self.reporter, self.conversation, Report.Reason.HARASSMENT
        )
        case = open_case([report], summary="harassment", priority=1)
        report.refresh_from_db()
        self.assertEqual(report.status, Report.Status.UNDER_REVIEW)
        self.assertEqual(report.moderation_case, case)

        resolve_case(
            case, self.moderator,
            action="warn", reason="first offence",
        )
        case.refresh_from_db()
        self.assertEqual(case.status, "actioned")
        self.assertIsNotNone(case.resolved_at)

    def test_dismiss_case(self):
        report = submit_report(
            self.reporter, self.conversation, Report.Reason.OTHER
        )
        case = open_case([report])
        dismiss_case(case)
        case.refresh_from_db()
        self.assertEqual(case.status, "dismissed")

    def test_suspend_and_lift_user(self):
        suspension = suspend_user(
            self.target_user, "spam", issued_by=self.moderator,
            ends_at=timezone.now() + timedelta(days=7),
        )
        self.assertTrue(suspension.is_active)
        lift_suspension(suspension, by=self.moderator)
        suspension.refresh_from_db()
        self.assertFalse(suspension.is_active)
        self.assertIsNotNone(suspension.lifted_at)


class ModerationNotificationTests(TestCase):
    def setUp(self):
        self.reporter = User.objects.create_user(username="n_reporter", password="x")
        self.moderator = User.objects.create_user(
            username="n_mod", password="x", is_staff=True
        )
        self.target_user = User.objects.create_user(username="n_target", password="x")
        self.conversation = Conversation.objects.create(
            created_by=self.target_user, kind=Conversation.Kind.DIRECT
        )
        ConversationParticipant.objects.create(
            conversation=self.conversation, user=self.target_user
        )

    def _open_case(self):
        report = submit_report(
            self.reporter, self.conversation, Report.Reason.HARASSMENT
        )
        return open_case([report], summary="test")

    def test_open_case_infers_subject_user(self):
        case = self._open_case()
        self.assertEqual(case.subject_user, self.target_user)

    def test_resolve_case_notifies_reporter_and_marks_report_resolved(self):
        from notifications.models import Notification

        case = self._open_case()
        report = case.reports.first()
        resolve_case(case, self.moderator, "warn", "first offence")
        report.refresh_from_db()
        self.assertEqual(report.status, Report.Status.RESOLVED)
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.reporter, kind=Notification.Kind.MODERATION
            ).exists()
        )
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.target_user, kind=Notification.Kind.MODERATION
            ).exists()
        )

    def test_dismiss_case_notifies_reporter_and_marks_dismissed(self):
        from notifications.models import Notification

        case = self._open_case()
        report = case.reports.first()
        dismiss_case(case)
        report.refresh_from_db()
        self.assertEqual(report.status, Report.Status.DISMISSED)
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.reporter, kind=Notification.Kind.MODERATION
            ).exists()
        )

    def test_suspend_user_notifies_user(self):
        from notifications.models import Notification

        suspend_user(self.target_user, "spam", issued_by=self.moderator)
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.target_user, kind=Notification.Kind.MODERATION
            ).exists()
        )


class ModerationEnforcementTests(TestCase):
    def setUp(self):
        self.reporter = User.objects.create_user(username="enforce_reporter", password="x")
        self.moderator = User.objects.create_user(
            username="enforce_mod", password="x", is_staff=True
        )
        self.author = User.objects.create_user(username="enforce_author", password="x")
        self.post = Post.objects.create(
            author=self.author, body="bad post", post_type=Post.PostType.PROGRESS
        )
        self.conversation = Conversation.objects.create(
            created_by=self.author, kind=Conversation.Kind.DIRECT
        )
        ConversationParticipant.objects.create(
            conversation=self.conversation, user=self.author
        )
        self.message = Message.objects.create(
            conversation=self.conversation, sender=self.author, body="bad message"
        )

    def _case_for(self, target):
        report = submit_report(self.reporter, target, Report.Reason.SPAM)
        return open_case([report], summary="enforcement")

    def test_remove_post_sets_removed_and_private(self):
        case = self._case_for(self.post)
        action = resolve_case(case, self.moderator, "remove_content", "spam")
        self.post.refresh_from_db()
        self.assertEqual(self.post.status, Post.Status.REMOVED)
        self.assertEqual(self.post.visibility, Post.Visibility.PRIVATE)
        self.assertTrue(action.enforcement_result["applied"])

    def test_hide_message_soft_deletes_and_reversal_restores(self):
        case = self._case_for(self.message)
        action = resolve_case(case, self.moderator, "hide_content", "spam")
        self.message.refresh_from_db()
        self.assertIsNotNone(self.message.deleted_at)
        self.assertTrue(action.enforcement_result["applied"])

        reversed_count = reverse_case_enforcement(case, self.moderator)
        self.message.refresh_from_db()
        self.assertEqual(reversed_count, 1)
        self.assertIsNone(self.message.deleted_at)
        action.refresh_from_db()
        self.assertIsNotNone(action.reversed_at)

    def test_suspend_user_creates_active_suspension(self):
        case = self._case_for(self.post)
        case.subject_user = self.author
        case.save(update_fields=["subject_user"])
        action = resolve_case(case, self.moderator, "suspend", "repeat spam")
        self.author.refresh_from_db()
        self.assertTrue(self.author.suspensions.filter(is_active=True).exists())
        self.assertTrue(action.enforcement_result["applied"])

    def test_ban_user_locks_account_and_reversal_restores(self):
        case = self._case_for(self.post)
        case.subject_user = self.author
        case.save(update_fields=["subject_user"])
        resolve_case(case, self.moderator, "ban", "severe abuse")
        self.author.refresh_from_db()
        self.assertFalse(self.author.is_active)
        self.assertTrue(self.author.is_locked)

        reverse_case_enforcement(case, self.moderator)
        self.author.refresh_from_db()
        self.assertTrue(self.author.is_active)
        self.assertFalse(self.author.is_locked)
        self.assertFalse(self.author.suspensions.filter(is_active=True).exists())
