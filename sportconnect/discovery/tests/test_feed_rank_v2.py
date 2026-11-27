from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.core.cache import cache
from django.test import TestCase

from analytics.models import ContentImpression
from discovery.scoring import (
    dedupe_impressed,
    diversify_items,
    feed_item_author_id,
)
from discovery.services import _apply_engagement_boost
from posts.models import Post

User = get_user_model()


def _post_item(post, score=10):
    return {"kind": "post", "object": post, "score": score, "reason": ""}


def _impress(user, post):
    ContentImpression.objects.create(
        user=user,
        content_type=ContentType.objects.get_for_model(Post),
        object_id=post.pk,
    )


class DiversifyItemsTests(TestCase):
    def test_limits_consecutive_same_author(self):
        items = [{"author": "a"}, {"author": "a"}, {"author": "a"}, {"author": "b"}]
        result = diversify_items(items, author_of=lambda i: i["author"])
        authors = [i["author"] for i in result]
        # No run of 3 identical authors within any window of 3.
        for i in range(len(authors) - 2):
            self.assertFalse(
                authors[i] == authors[i + 1] == authors[i + 2]
            )
        self.assertEqual(len(result), 4)

    def test_preserves_all_items(self):
        items = [{"author": "a"}] * 5 + [{"author": "b"}] * 5
        result = diversify_items(items, author_of=lambda i: i["author"])
        self.assertEqual(len(result), 10)


class DedupeImpressedTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(username="dedupe", password="pw")
        self.author = User.objects.create_user(username="dedupe_author", password="pw")

    def _feed_with_posts(self, posts):
        return {
            "following": [],
            "local": [],
            "trending": [],
            "recommended": [_post_item(p) for p in posts],
            "educational": [],
        }

    def test_seen_post_removed_from_recommended(self):
        p1 = Post.objects.create(
            author=self.author, body="one", visibility=Post.Visibility.PUBLIC
        )
        p2 = Post.objects.create(
            author=self.author, body="two", visibility=Post.Visibility.PUBLIC
        )
        _impress(self.user, p1)
        feed = self._feed_with_posts([p1, p2])
        dedupe_impressed(feed, self.user)
        remaining = [i["object"] for i in feed["recommended"]]
        self.assertEqual(remaining, [p2])

    def test_other_buckets_untouched(self):
        p1 = Post.objects.create(
            author=self.author, body="one", visibility=Post.Visibility.PUBLIC
        )
        _impress(self.user, p1)
        feed = {
            "following": [_post_item(p1)],
            "local": [],
            "trending": [],
            "recommended": [],
            "educational": [],
        }
        dedupe_impressed(feed, self.user)
        self.assertEqual(len(feed["following"]), 1)

    def test_old_impression_does_not_dedupe(self):
        from datetime import timedelta

        from django.utils import timezone

        p1 = Post.objects.create(
            author=self.author, body="one", visibility=Post.Visibility.PUBLIC
        )
        _impress(self.user, p1)
        ContentImpression.objects.filter(object_id=p1.pk).update(
            created_at=timezone.now() - timedelta(days=30)
        )
        feed = self._feed_with_posts([p1])
        dedupe_impressed(feed, self.user)
        self.assertEqual(len(feed["recommended"]), 1)


class ImpressionBoostTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(username="booster", password="pw")
        self.author = User.objects.create_user(username="boost_author", password="pw")

    def test_seen_not_engaged_scores_lower(self):
        seen = Post.objects.create(
            author=self.author, body="seen", visibility=Post.Visibility.PUBLIC
        )
        fresh = Post.objects.create(
            author=self.author, body="fresh", visibility=Post.Visibility.PUBLIC
        )
        _impress(self.user, seen)
        feed = {
            "recommended": [_post_item(seen), _post_item(fresh)],
        }
        _apply_engagement_boost(self.user, feed, taste={
            "author_ids": set(), "sport_ids": set(),
            "interest_ids": set(), "hashtag_ids": set(),
        })
        scores = {i["object"].pk: i["score"] for i in feed["recommended"]}
        self.assertLess(scores[seen.pk], scores[fresh.pk])
