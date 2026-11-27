from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.test import TestCase

from moderation.models import ModerationCase, Report, Suspension
from moderation.services import dismiss_case, lift_suspension, open_case, suspend_user

User = get_user_model()


class ModerationTests(TestCase):
    def setUp(self):
        self.reporter = User.objects.create_user(username="reporter", password="pw")
        self.target_user = User.objects.create_user(username="target", password="pw")
        self.staff = User.objects.create_user(username="staff", password="pw", is_staff=True)
        ct = ContentType.objects.get_for_model(self.target_user)
        self.report = Report.objects.create(
            reporter=self.reporter,
            content_type=ct,
            object_id=self.target_user.pk,
            reason=Report.Reason.SPAM,
        )

    def test_open_and_dismiss_case(self):
        case = open_case([self.report], summary="Spam report")
        self.assertEqual(case.status, ModerationCase.Status.OPEN)
        self.report.refresh_from_db()
        self.assertEqual(self.report.status, Report.Status.UNDER_REVIEW)
        dismiss_case(case)
        case.refresh_from_db()
        self.assertEqual(case.status, ModerationCase.Status.DISMISSED)

    def test_suspend_and_lift_user(self):
        suspension = suspend_user(self.target_user, "Violation", self.staff)
        self.assertTrue(suspension.is_active)
        lift_suspension(suspension)
        suspension.refresh_from_db()
        self.assertFalse(suspension.is_active)

    def test_report_sla_breach(self):
        from datetime import timedelta
        from django.utils import timezone

        # Standard reason (spam): 72h SLA — fresh report is not breached.
        self.assertFalse(self.report.sla_breached)
        Report.objects.filter(pk=self.report.pk).update(
            created_at=timezone.now() - timedelta(hours=73)
        )
        self.report.refresh_from_db()
        self.assertTrue(self.report.sla_breached)

        # High-priority reason: 24h SLA.
        self.report.reason = Report.Reason.HATE_SPEECH
        self.report.status = Report.Status.RESOLVED
        self.assertFalse(self.report.sla_breached)
