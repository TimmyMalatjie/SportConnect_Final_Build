from django.contrib.auth import get_user_model
from django.test import TestCase

from core.models import SoftDeleteModel
from discovery.models import SavedSearch, SearchQueryLog
from posts.models import Post

User = get_user_model()


class SearchDiscoveryTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="searcher", password="pw")

    def test_saved_search_stores_query_and_filters(self):
        s = SavedSearch.objects.create(
            user=self.user, name="Trail runs", query="trail",
            filters={"sport": "running"}, alert_enabled=True,
        )
        self.assertEqual(s.filters["sport"], "running")
        self.assertTrue(s.alert_enabled)

    def test_search_query_log_records_result_count(self):
        log = SearchQueryLog.objects.create(user=self.user, query="5k", result_count=12)
        self.assertEqual(log.result_count, 12)

    def test_soft_deleted_content_excluded_from_default_manager(self):
        author = User.objects.create_user(username="authorx", password="pw")
        post = Post.objects.create(author=author, body="hi", post_type="progress")
        post.soft_delete()
        self.assertNotIn(post, Post.objects.all())
        self.assertIn(post, Post.all_objects.all())
