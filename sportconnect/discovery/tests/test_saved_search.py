from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from discovery.models import SavedSearch
from discovery.services import run_saved_search_alerts
from posts.models import Post

User = get_user_model()


class SavedSearchAlertTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("searcher", password="pw")
        self.saved = SavedSearch.objects.create(
            user=self.user, name="running", query="marathon", alert_enabled=True
        )

    def _post(self, body, created_at=None):
        post = Post.objects.create(author=self.user, body=body)
        if created_at:
            Post.objects.filter(pk=post.pk).update(created_at=created_at)
            post.refresh_from_db()
        return post

    def test_first_run_baselines_at_search_creation(self):
        # A post older than the saved search must not alert.
        old = self._post(
            "old marathon post",
            created_at=self.saved.created_at - timedelta(days=1),
        )
        sent = run_saved_search_alerts()
        self.assertEqual(sent, 0)
        self.saved.refresh_from_db()
        self.assertIn("last_alerted_at", self.saved.filters)

    def test_new_match_triggers_single_alert(self):
        # Backdate the search so the new post is unambiguously "after" it
        # (Windows clock granularity can make created_at values tie).
        SavedSearch.objects.filter(pk=self.saved.pk).update(
            created_at=timezone.now() - timedelta(days=1)
        )
        self.saved.refresh_from_db()
        self._post("fresh marathon tips")
        sent = run_saved_search_alerts()
        self.assertEqual(sent, 1)
        # Second run with no new items must not re-alert.
        sent = run_saved_search_alerts()
        self.assertEqual(sent, 0)

    def test_unrelated_new_post_does_not_alert(self):
        self._post("cooking pasta")
        sent = run_saved_search_alerts()
        self.assertEqual(sent, 0)


class SearchRankingTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("finder", password="pw")

    def test_search_returns_matching_posts(self):
        Post.objects.create(author=self.user, body="tips for marathon training")
        self.client.force_login(self.user)
        response = self.client.get("/discovery/search/", {"q": "marathon"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "marathon training")

    def test_search_category_posts_filters(self):
        Post.objects.create(author=self.user, body="unrelated content")
        self.client.force_login(self.user)
        response = self.client.get(
            "/discovery/search/", {"q": "marathon", "category": "posts"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "unrelated content")
