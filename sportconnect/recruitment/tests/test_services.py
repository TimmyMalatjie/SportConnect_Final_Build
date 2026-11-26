from django.contrib.auth import get_user_model
from django.test import TestCase

from recruitment.exceptions import RecruitmentStateError
from recruitment.models import RecruitmentApplication, RecruitmentPost
from recruitment.services import (
    review_application,
    submit_application,
    withdraw_application,
)
from teams.models import Team, TeamMembership

User = get_user_model()


class RecruitmentServiceTests(TestCase):
    def setUp(self):
        self.manager = User.objects.create_user(username="rec_manager", password="x")
        self.applicant = User.objects.create_user(username="rec_applicant", password="x")
        self.team = Team.objects.create(name="Test FC", manager=self.manager)
        self.post = RecruitmentPost.objects.create(
            team=self.team,
            posted_by=self.manager,
            title="Trialist wanted",
            post_kind=RecruitmentPost.PostKind.TRYOUT,
            status=RecruitmentPost.Status.ACTIVE,
        )

    def test_submit_creates_application(self):
        application = submit_application(self.applicant, self.post, message="hi")
        self.assertEqual(application.status, RecruitmentApplication.Status.SUBMITTED)
        self.assertEqual(application.applicant, self.applicant)

    def test_review_transition_and_event(self):
        application = submit_application(self.applicant, self.post)
        review_application(
            application, RecruitmentApplication.Status.IN_REVIEW, self.manager
        )
        application.refresh_from_db()
        self.assertEqual(application.status, RecruitmentApplication.Status.IN_REVIEW)
        self.assertEqual(application.reviewed_by, self.manager)

    def test_invalid_transition_rejected(self):
        application = submit_application(self.applicant, self.post)
        with self.assertRaises(RecruitmentStateError):
            review_application(
                application, RecruitmentApplication.Status.WITHDRAWN, self.manager
            )

    def test_accept_creates_team_membership(self):
        application = submit_application(self.applicant, self.post)
        review_application(
            application, RecruitmentApplication.Status.ACCEPTED, self.manager
        )
        self.assertTrue(
            TeamMembership.objects.filter(
                team=self.team,
                user=self.applicant,
                status=TeamMembership.Status.ACTIVE,
            ).exists()
        )

    def test_rejecting_accepted_application_revokes_membership(self):
        application = submit_application(self.applicant, self.post)
        review_application(
            application, RecruitmentApplication.Status.ACCEPTED, self.manager
        )
        review_application(
            application, RecruitmentApplication.Status.REJECTED, self.manager
        )
        self.assertFalse(
            TeamMembership.objects.filter(
                team=self.team,
                user=self.applicant,
                status=TeamMembership.Status.ACTIVE,
            ).exists()
        )

    def test_withdraw_accepted_revokes_membership(self):
        application = submit_application(self.applicant, self.post)
        review_application(
            application, RecruitmentApplication.Status.ACCEPTED, self.manager
        )
        withdraw_application(application, actor=self.applicant)
        application.refresh_from_db()
        self.assertEqual(application.status, RecruitmentApplication.Status.WITHDRAWN)
        self.assertFalse(
            TeamMembership.objects.filter(
                team=self.team,
                user=self.applicant,
                status=TeamMembership.Status.ACTIVE,
            ).exists()
        )

    def test_cannot_withdraw_rejected(self):
        application = submit_application(self.applicant, self.post)
        review_application(
            application, RecruitmentApplication.Status.REJECTED, self.manager
        )
        with self.assertRaises(RecruitmentStateError):
            withdraw_application(application, actor=self.applicant)
