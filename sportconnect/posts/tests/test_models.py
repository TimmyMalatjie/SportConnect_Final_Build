from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from posts.models import Post, Reaction
from taxonomy.models import Hashtag

User = get_user_model()


class PostTests(TestCase):
    def setUp(self):
        self.author = User.objects.create_user(username="poster1", password="pw")
        self.post = Post.objects.create(
            author=self.author,
            body="Morning run done",
            post_type=Post.PostType.TRAINING_UPDATE,
        )

    def test_default_status_published(self):
        self.assertEqual(self.post.status, "published")

    def test_soft_delete_sets_deleted_at(self):
        self.post.soft_delete()
        self.assertIsNotNone(self.post.deleted_at)

    def test_hashtag_m2m(self):
        tag = Hashtag.objects.create(name="run")
        self.post.hashtags.add(tag)
        self.assertIn(tag, self.post.hashtags.all())


class ReactionTests(TestCase):
    def test_reaction_unique_per_type(self):
        author = User.objects.create_user(username="author2", password="pw")
        post = Post.objects.create(author=author, body="x", post_type="progress")
        user = User.objects.create_user(username="reactor1", password="pw")
        reaction = Reaction(user=user, reaction_type="like", target=post)
        reaction.save()
        with self.assertRaises(Exception):
            Reaction(user=user, reaction_type="like", target=post).save()
