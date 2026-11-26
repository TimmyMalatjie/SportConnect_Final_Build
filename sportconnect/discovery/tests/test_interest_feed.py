from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from discovery.services import build_algorithm_feed
from posts.models import Post
from privacy.models import PrivacySetting
from taxonomy.models import Interest, UserInterest

User = get_user_model()


class InterestFeedTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="interest_runner", password="pw")
        self.other = User.objects.create_user(username="other_runner", password="pw")

    def test_recommendations_match_selected_interests(self):
        interest = Interest.objects.create(
            name="Test Zone Training",
            category=Interest.Category.TRAINING_METHOD,
        )
        UserInterest.objects.create(user=self.user, interest=interest)
        post = Post.objects.create(
            author=self.other,
            body="A steady Zone 2 session",
            post_type=Post.PostType.TRAINING_UPDATE,
            visibility=Post.Visibility.PUBLIC,
        )
        post.interests.add(interest)

        feed = build_algorithm_feed(self.user, limit=25)

        self.assertIn(
            post,
            [item["object"] for item in feed["recommended"]],
        )

    def test_personalized_feed_excludes_private_posts(self):
        private_post = Post.objects.create(
            author=self.other,
            body="Private achievement",
            post_type=Post.PostType.ACHIEVEMENT,
            visibility=Post.Visibility.PRIVATE,
        )

        feed = build_algorithm_feed(self.user, limit=25)

        all_posts = [
            item["object"]
            for bucket in feed.values()
            for item in bucket
            if item["kind"] == "post"
        ]
        self.assertNotIn(private_post, all_posts)

    def test_interest_search_returns_matching_public_content(self):
        interest = Interest.objects.create(
            name="Test Zone Training",
            category=Interest.Category.TRAINING_METHOD,
        )
        post = Post.objects.create(
            author=self.other,
            body="Test Zone training discussion",
            post_type=Post.PostType.TRAINING_UPDATE,
            visibility=Post.Visibility.PUBLIC,
        )
        post.interests.add(interest)
        self.client.force_login(self.user)

        response = self.client.get(
            reverse("discovery:search"),
            {"q": "Test Zone", "category": "interests"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(interest, response.context["results"]["interests"])
        self.assertIn(post, response.context["results"]["interest_posts"])

    def test_location_search_only_returns_profiles_that_share_location(self):
        visible = User.objects.create_user(username="visible_runner", password="pw")
        hidden = User.objects.create_user(username="hidden_runner", password="pw")
        visible.profile.location = "Cape Town"
        visible.profile.save()
        hidden.profile.location = "Cape Town"
        hidden.profile.save()
        PrivacySetting.objects.create(
            user=visible,
            visibility="public",
            location_sharing="approximate",
            content_visibility_categories={"location": "public"},
        )
        PrivacySetting.objects.create(
            user=hidden,
            visibility="public",
            location_sharing="approximate",
            content_visibility_categories={"location": "private"},
        )

        self.client.force_login(self.user)
        response = self.client.get(
            reverse("discovery:search"),
            {"q": "runner", "location": "Cape Town", "category": "users"},
        )

        self.assertEqual(response.status_code, 200)
        results = response.context["results"]["users"]
        self.assertIn(visible.profile, results)
        self.assertNotIn(hidden.profile, results)
