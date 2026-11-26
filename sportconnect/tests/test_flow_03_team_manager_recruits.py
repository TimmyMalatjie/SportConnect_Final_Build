"""
Flow 03 - Team Manager Recruits Players

Mirrors the Lindiwe / Durban Ladies Rugby scenario from the spec:
create a team profile, post a recruitment need, receive and review
applications, accept players into the roster.
"""
from django.test import TestCase
from django.utils import timezone

from accounts.models import User
from recruitment.models import RecruitmentApplication, RecruitmentPost
from recruitment.services import review_application, submit_application
from teams.models import Team, TeamMembership
from tests.helpers import make_user


class TeamManagerRecruitmentTests(TestCase):
    def test_team_manager_recruits_players_flow(self):
        manager = make_user("lindiwe", role=User.SignupRole.TEAM_MANAGER)
        self.assertEqual(manager.signup_role, User.SignupRole.TEAM_MANAGER)
        self.assertTrue(hasattr(manager, "profile"))

        team = Team.objects.create(
            name="Durban Ladies Rugby Club",
            manager=manager,
            visibility="public",
            description="Women's rugby in Durban",
        )

        post = RecruitmentPost.objects.create(
            team=team,
            posted_by=manager,
            title="Looking for Fly-half and two props",
            post_kind=RecruitmentPost.PostKind.PLAYER_WANTED,
            status=RecruitmentPost.Status.ACTIVE,
            description="Tryouts at King's Park",
            positions="Fly-half, Prop, Prop",
            visibility="public",
        )

        applicant_one = make_user("player_one")
        applicant_two = make_user("player_two")

        application_one = submit_application(
            applicant_one,
            post,
            message="Club level fly-half, keen for tryouts.",
            position="Fly-half",
        )
        application_two = submit_application(
            applicant_two,
            post,
            message="Experienced prop available Saturdays.",
            position="Prop",
        )

        self.assertEqual(
            RecruitmentApplication.objects.filter(post=post).count(), 2
        )
        self.assertEqual(
            application_one.status, RecruitmentApplication.Status.SUBMITTED
        )

        review_application(
            application_one, RecruitmentApplication.Status.IN_REVIEW, manager
        )
        application_one.refresh_from_db()
        self.assertEqual(
            application_one.status, RecruitmentApplication.Status.IN_REVIEW
        )
        self.assertEqual(application_one.reviewed_by, manager)
        self.assertIsNotNone(application_one.reviewed_at)

        review_application(
            application_one, RecruitmentApplication.Status.ACCEPTED, manager
        )
        application_two.refresh_from_db()
        review_application(
            application_two, RecruitmentApplication.Status.ACCEPTED, manager
        )

        membership_one = TeamMembership.objects.get(team=team, user=applicant_one)
        membership_two = TeamMembership.objects.get(team=team, user=applicant_two)
        self.assertEqual(membership_one.status, TeamMembership.Status.ACTIVE)
        self.assertEqual(membership_one.role, TeamMembership.Role.PLAYER)
        self.assertEqual(membership_two.status, TeamMembership.Status.ACTIVE)
        self.assertEqual(membership_one.joined_on, timezone.localdate())

        team.refresh_from_db()
        self.assertEqual(team.member_count, 2)

        # Re-reviewing an accepted application must not duplicate roster places.
        review_application(
            application_one, RecruitmentApplication.Status.ACCEPTED, manager
        )
        self.assertEqual(
            TeamMembership.objects.filter(team=team, user=applicant_one).count(), 1
        )
        team.refresh_from_db()
        self.assertEqual(team.member_count, 2)
