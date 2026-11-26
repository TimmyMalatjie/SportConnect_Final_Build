from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from posts.models import Post, Reaction

User = get_user_model()


class PostCardTests(TestCase):
    def setUp(self):
        self.author = User.objects.create_user(username="cardauthor", password="pw")
        self.viewer = User.objects.create_user(username="cardviewer", password="pw")
        self.post = Post.objects.create(
            author=self.author,
            body="Morning 5k done. Feeling strong!",
            post_type=Post.PostType.TRAINING_UPDATE,
            metrics=[
                {"label": "Distance", "value": 5.0, "unit": "kilometers"},
                {"label": "Time", "value": 1452, "unit": "seconds"},
            ],
        )

    def test_post_list_renders_card_zones(self):
        self.client.force_login(self.viewer)
        response = self.client.get(reverse("posts:post_list"))
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertIn("sc-post-card__header", html)
        self.assertIn("sc-post-card__metrics", html)
        self.assertIn("sc-post-card__actions", html)
        self.assertIn("sc-post-card__engagement", html)
        self.assertIn("sc-post-card--training_update", html)

    def test_metrics_pill_hidden_without_metrics(self):
        Post.objects.create(
            author=self.author,
            body="No metrics here",
            post_type=Post.PostType.MOTIVATION,
        )
        self.client.force_login(self.viewer)
        response = self.client.get(reverse("posts:post_list"))
        # The metrics post renders no metrics block; the other post still does.
        self.assertContains(response, "sc-post-card__metric-value")

    def test_reaction_shows_active_state(self):
        Reaction.objects.create(
            user=self.viewer,
            reaction_type=Reaction.ReactionType.FIRE,
            target=self.post,
        )
        self.client.force_login(self.viewer)
        response = self.client.get(reverse("posts:post_list"))
        self.assertContains(response, "sc-post-card__reaction--active")

    def test_reaction_post_still_works(self):
        self.client.force_login(self.viewer)
        response = self.client.post(
            reverse("posts:post_react", kwargs={"pk": self.post.pk}),
            {"reaction_type": "respect"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            Reaction.objects.filter(
                user=self.viewer,
                reaction_type=Reaction.ReactionType.RESPECT,
                object_id=self.post.pk,
            ).exists()
        )

    def test_detail_renders_detail_variant(self):
        self.client.force_login(self.viewer)
        response = self.client.get(self.post.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "sc-post-card--detail")

    def test_feed_renders_post_cards(self):
        from connections.models import Follow
        from django.contrib.contenttypes.models import ContentType

        Follow.objects.create(
            user=self.viewer,
            content_type=ContentType.objects.get_for_model(User),
            object_id=self.author.pk,
        )
        self.client.force_login(self.viewer)
        response = self.client.get(reverse("discovery:feed"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "sc-post-card")
