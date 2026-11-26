from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.core.cache import cache
from django.test import TestCase

from discovery.services import _user_taste_profile, build_algorithm_feed
from posts.models import Comment, Post, Reaction
from taxonomy.models import Interest

User = get_user_model()


class TasteProfileTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(username="taster", password="pw")
        self.author = User.objects.create_user(username="poster", password="pw")
        self.interest = Interest.objects.create(
            name="Hill Repeats", category=Interest.Category.TRAINING_METHOD
        )
        self.engaged_post = Post.objects.create(
            author=self.author,
            body="Hill repeat session",
            post_type=Post.PostType.TRAINING_UPDATE,
            visibility=Post.Visibility.PUBLIC,
        )
        self.engaged_post.interests.add(self.interest)

    def _react(self, post=None):
        Reaction.objects.create(
            user=self.user,
            content_type=ContentType.objects.get_for_model(Post),
            object_id=(post or self.engaged_post).pk,
            reaction_type=Reaction.ReactionType.LIKE,
        )

    def test_taste_profile_from_reaction(self):
        self._react()
        profile = _user_taste_profile(self.user)
        self.assertIn(self.interest.pk, profile["interest_ids"])
        self.assertIn(self.author.pk, profile["author_ids"])

    def test_taste_profile_from_comment(self):
        Comment.objects.create(
            author=self.user,
            content_type=ContentType.objects.get_for_model(Post),
            object_id=self.engaged_post.pk,
            body="Great session!",
        )
        profile = _user_taste_profile(self.user)
        self.assertIn(self.interest.pk, profile["interest_ids"])

    def test_recommended_bucket_surfaces_taste_matches(self):
        self._react()
        # A second post sharing the interest but from another author.
        other_author = User.objects.create_user(username="otherposter", password="pw")
        match_post = Post.objects.create(
            author=other_author,
            body="More hill repeats",
            post_type=Post.PostType.TRAINING_UPDATE,
            visibility=Post.Visibility.PUBLIC,
        )
        match_post.interests.add(self.interest)

        feed = build_algorithm_feed(self.user, limit=25)
        rec_objects = [i["object"] for i in feed["recommended"]]
        self.assertIn(match_post, rec_objects)
