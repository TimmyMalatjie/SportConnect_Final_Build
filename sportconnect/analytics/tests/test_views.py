from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from analytics.models import ContentImpression, ConversionEvent, ProfileViewEvent
from athletes.models import Goal, GoalMilestone
from bookings.models import Booking, Service
from coaching.models import CoachingRelationship
from connections.models import Follow
from events.models import Event, EventRegistration
from posts.models import Comment, Post, Reaction
from profiles.models import Achievement, AthleteProfile, ProfessionalProfile
from recruitment.models import RecruitmentApplication, RecruitmentPost
from teams.models import AttendanceRecord, Team, TeamMembership, TeamTrainingSession
from training.models import WorkoutSession

User = get_user_model()


class AnalyticsDashboardViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("analytics-owner", password="pw-12345-test")
        cls.other_user = User.objects.create_user(
            "analytics-other", password="pw-12345-test"
        )
        cls.content_type = ContentType.objects.get_for_model(User)
        ContentImpression.objects.create(
            user=cls.user,
            owner=cls.user,
            content_type=cls.content_type,
            object_id=cls.other_user.pk,
            surface="feed",
        )
        ConversionEvent.objects.create(
            user=cls.user,
            owner=cls.user,
            kind=ConversionEvent.Kind.BOOKING,
            value_amount="125.00",
        )
        ContentImpression.objects.create(
            user=cls.other_user,
            owner=cls.other_user,
            content_type=cls.content_type,
            object_id=cls.user.pk,
            surface="other-only-surface",
        )

    def test_dashboard_uses_dashboard_template_and_only_shows_current_users_events(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("analytics:dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "analytics/dashboard.html")
        self.assertEqual(response.context["analytics_counts"]["impressions"], 1)
        self.assertEqual(response.context["analytics_counts"]["conversions"], 1)
        self.assertContains(response, "Content impressions")
        self.assertContains(response, "Booking")
        self.assertNotContains(response, "other-only-surface")

    def test_dashboard_filters_by_date_and_activity_type(self):
        self.client.force_login(self.user)

        response = self.client.get(
            reverse("analytics:dashboard"),
            {"start_date": "2099-01-01", "metric_type": "impressions"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["analytics_counts"]["impressions"], 0)
        self.assertFalse(response.context["show_profile_views"])
        self.assertTrue(response.context["show_impressions"])
        self.assertFalse(response.context["show_conversions"])

    def test_dashboard_aggregates_owned_post_engagement_and_follower_growth(self):
        post = Post.objects.create(
            author=self.user,
            body="A public training update",
            post_type=Post.PostType.TRAINING_UPDATE,
        )
        post_type = ContentType.objects.get_for_model(Post)
        Reaction.objects.create(
            user=self.other_user,
            reaction_type=Reaction.ReactionType.LIKE,
            content_type=post_type,
            object_id=post.pk,
        )
        Comment.objects.create(
            author=self.other_user,
            content_type=post_type,
            object_id=post.pk,
            body="Great work",
        )
        ContentImpression.objects.create(
            user=self.other_user,
            owner=self.user,
            content_type=post_type,
            object_id=post.pk,
            surface="post_detail",
        )
        ProfileViewEvent.objects.create(
            profile=self.user.profile, viewer=self.other_user
        )
        user_type = ContentType.objects.get_for_model(User)
        Follow.objects.create(
            user=self.other_user,
            content_type=user_type,
            object_id=self.user.pk,
        )
        self.client.force_login(self.user)

        response = self.client.get(reverse("analytics:dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["post_engagement"]["reaction_count"], 1)
        self.assertEqual(response.context["post_engagement"]["comment_count"], 1)
        self.assertEqual(response.context["post_engagement"]["impression_count"], 1)
        self.assertEqual(response.context["follower_count"], 1)
        self.assertEqual(response.context["analytics_counts"]["profile_views"], 1)
        self.assertNotContains(response, self.other_user.username)

    def test_athlete_dashboard_shows_training_goals_and_achievement_timeline(self):
        profile = self.user.profile
        AthleteProfile.objects.create(profile=profile)
        now = timezone.now()
        WorkoutSession.objects.create(
            profile=profile,
            started_at=now - timedelta(minutes=45),
            ended_at=now,
            title="Tempo session",
        )
        goal = Goal.objects.create(
            profile=profile,
            title="Build endurance",
            target_value=10,
            target_unit="km",
        )
        GoalMilestone.objects.create(
            goal=goal,
            title="First milestone",
            target_value=5,
            completed_on=timezone.localdate(),
        )
        GoalMilestone.objects.create(
            goal=goal,
            title="Final milestone",
            target_value=10,
        )
        Achievement.objects.create(
            profile=profile,
            title="First race",
            achieved_on=timezone.localdate(),
        )
        self.client.force_login(self.user)

        response = self.client.get(reverse("analytics:dashboard"))

        self.assertTrue(response.context["is_athlete"])
        self.assertEqual(
            response.context["athlete_insights"]["training"]["session_count"], 1
        )
        self.assertEqual(
            response.context["athlete_insights"]["training"]["minutes"], 45
        )
        self.assertEqual(response.context["athlete_insights"]["goals"][0]["progress"], 50)
        self.assertContains(response, "First race")

    def test_professional_dashboard_shows_client_retention_and_booking_conversion(self):
        ProfessionalProfile.objects.create(profile=self.user.profile)
        relationship = CoachingRelationship.objects.create(
            coach=self.user,
            client=self.other_user,
            status=CoachingRelationship.Status.ACTIVE,
        )
        self.assertEqual(relationship.status, CoachingRelationship.Status.ACTIVE)
        service = Service.objects.create(owner=self.user, name="Coaching")
        Booking.objects.create(
            owner=self.other_user,
            service=service,
            starts_at=timezone.now(),
        )
        ProfileViewEvent.objects.create(
            profile=self.user.profile, viewer=self.other_user
        )
        self.client.force_login(self.user)

        response = self.client.get(reverse("analytics:dashboard"))

        insights = response.context["professional_insights"]
        self.assertTrue(response.context["is_professional"])
        self.assertEqual(insights["active_clients"], 1)
        self.assertEqual(insights["client_retention_rate"], 100)
        self.assertEqual(insights["booking_count"], 1)
        self.assertEqual(insights["profile_to_booking_rate"], 100)

    def test_team_dashboard_is_scoped_to_manager_and_reports_attendance_and_recruiting(self):
        team = Team.objects.create(name="Analytics Team", manager=self.user)
        membership = TeamMembership.objects.create(
            team=team,
            user=self.other_user,
            status=TeamMembership.Status.ACTIVE,
        )
        session = TeamTrainingSession.objects.create(
            team=team,
            title="Team practice",
            starts_at=timezone.now(),
        )
        AttendanceRecord.objects.create(
            session=session,
            user=membership.user,
            status=AttendanceRecord.Status.ATTENDED,
        )
        event = Event.objects.create(
            title="Team event",
            event_type=Event.EventType.TRAINING,
            organizer=self.user,
            team=team,
            status=Event.Status.PUBLISHED,
            starts_at=timezone.now(),
        )
        EventRegistration.objects.create(
            event=event,
            user=self.other_user,
            status=EventRegistration.Status.ATTENDED,
        )
        recruitment_post = RecruitmentPost.objects.create(
            team=team,
            posted_by=self.user,
            title="Trial place",
            post_kind=RecruitmentPost.PostKind.TRYOUT,
            status=RecruitmentPost.Status.ACTIVE,
        )
        RecruitmentApplication.objects.create(
            post=recruitment_post,
            applicant=self.other_user,
        )
        ContentImpression.objects.create(
            owner=self.user,
            team=team,
            content_type=ContentType.objects.get_for_model(Team),
            object_id=team.pk,
            surface="team_detail",
        )
        self.client.force_login(self.user)

        response = self.client.get(reverse("analytics:dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["teams"]), 1)
        metrics = response.context["teams"][0]
        self.assertEqual(metrics["active_members"], 1)
        self.assertEqual(metrics["training_attendance"], 1)
        self.assertEqual(metrics["event_attendance"], 1)
        self.assertEqual(metrics["impression_count"], 1)
        self.assertEqual(metrics["application_count"], 1)
        self.client.force_login(self.other_user)
        other_response = self.client.get(reverse("analytics:dashboard"))
        self.assertEqual(other_response.context["teams"], [])
        self.assertNotContains(other_response, team.name)

    def test_dashboard_requires_login(self):
        response = self.client.get(reverse("analytics:dashboard"))

        self.assertRedirects(
            response,
            f"{reverse('accounts:login')}?next={reverse('analytics:dashboard')}",
            fetch_redirect_response=False,
        )
