from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.test import TestCase
from django.urls import reverse

from analytics.models import TrafficSource
from analytics.services import record_impression, record_profile_view
from coaching.models import CoachingRelationship
from connections.models import Follow
from posts.models import Post
from reputation.models import Review

User = get_user_model()


class ProfessionalDashboardTests(TestCase):
    def setUp(self):
        self.professional = User.objects.create_user(
            username="dashboard_pro", password="pw"
        )
        self.client_user = User.objects.create_user(
            username="dashboard_client", password="pw"
        )
        self.follower = User.objects.create_user(
            username="dashboard_follower", password="pw"
        )

    def test_dashboard_unifies_followers_reviews_and_search_performance(self):
        CoachingRelationship.objects.create(
            coach=self.professional,
            client=self.client_user,
            status=CoachingRelationship.Status.ACTIVE,
        )
        Follow.objects.create(
            user=self.follower,
            content_type=ContentType.objects.get_for_model(User),
            object_id=self.professional.pk,
        )
        Review.objects.create(
            reviewer=self.follower,
            reviewee=self.professional,
            rating=5,
            body="Excellent coaching.",
        )
        record_profile_view(
            self.professional.profile,
            viewer=self.follower,
            source=TrafficSource.SEARCH,
        )
        post = Post.objects.create(
            author=self.professional,
            body="A searchable training article",
            post_type=Post.PostType.TRAINING_TIP,
            status=Post.Status.PUBLISHED,
            visibility=Post.Visibility.PUBLIC,
            meta_title="Training article",
            meta_description="A useful training article.",
        )
        record_impression(
            post, user=self.follower, source=TrafficSource.SEARCH
        )

        self.client.force_login(self.professional)
        response = self.client.get(reverse("coaching:professional_dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["active_clients"].count(), 1)
        self.assertEqual(response.context["follower_count"], 1)
        self.assertEqual(response.context["review_summary"]["count"], 1)
        self.assertEqual(response.context["search_profile_views"], 1)
        self.assertEqual(response.context["search_content_impressions"], 1)
        self.assertEqual(response.context["seo_optimized_posts"], 1)
        self.assertContains(response, "SEO performance")
