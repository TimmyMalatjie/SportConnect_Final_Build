from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from posts.models import Post

User = get_user_model()


class ContentStudioTests(TestCase):
    def setUp(self):
        self.author = User.objects.create_user(username="studio_author", password="pw")
        self.other = User.objects.create_user(username="studio_other", password="pw")
        self.client.force_login(self.author)

    def test_autosave_creates_and_updates_only_owned_drafts(self):
        response = self.client.post(
            reverse("posts:post_autosave"),
            {
                "body": "Draft in progress",
                "post_type": Post.PostType.PROGRESS,
                "visibility": Post.Visibility.PUBLIC,
                "meta_title": "Draft search title",
                "meta_description": "Draft search description.",
            },
        )

        self.assertEqual(response.status_code, 200)
        draft = Post.objects.get(pk=response.json()["post_id"])
        self.assertEqual(draft.status, Post.Status.DRAFT)
        self.assertEqual(draft.meta_title, "Draft search title")

        response = self.client.post(
            reverse("posts:post_autosave"),
            {
                "post_id": draft.pk,
                "body": "Updated draft",
                "post_type": Post.PostType.PROGRESS,
                "visibility": Post.Visibility.PUBLIC,
            },
        )
        draft.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(draft.body, "Updated draft")

        another_draft = Post.objects.create(
            author=self.other,
            body="Private draft",
            post_type=Post.PostType.PROGRESS,
            status=Post.Status.DRAFT,
        )
        response = self.client.post(
            reverse("posts:post_autosave"),
            {
                "post_id": another_draft.pk,
                "body": "Attempted edit",
                "post_type": Post.PostType.PROGRESS,
                "visibility": Post.Visibility.PUBLIC,
            },
        )
        self.assertEqual(response.status_code, 404)

    def test_scheduled_posts_are_managed_and_published_when_due(self):
        publish_at = timezone.localtime(timezone.now() + timedelta(days=2))
        response = self.client.post(
            reverse("posts:post_create"),
            {
                "body": "Scheduled workout update",
                "post_type": Post.PostType.TRAINING_UPDATE,
                "visibility": Post.Visibility.PUBLIC,
                "status": Post.Status.SCHEDULED,
                "publish_at": publish_at.strftime("%Y-%m-%dT%H:%M"),
            },
        )
        self.assertEqual(response.status_code, 302)
        scheduled = Post.objects.get(author=self.author)
        self.assertEqual(scheduled.status, Post.Status.SCHEDULED)
        self.assertEqual(response.url, reverse("posts:content_studio"))
        Post.objects.create(
            author=self.other,
            body="Another user's scheduled post",
            post_type=Post.PostType.TRAINING_UPDATE,
            status=Post.Status.SCHEDULED,
            publish_at=scheduled.publish_at,
        )
        scheduled_month = timezone.localtime(scheduled.publish_at).strftime("%Y-%m")
        calendar_response = self.client.get(
            f"{reverse('posts:post_calendar')}?month={scheduled_month}"
        )
        self.assertContains(calendar_response, "Scheduled workout update")
        self.assertNotContains(calendar_response, "Another user's scheduled post")

        scheduled.publish_at = timezone.now() - timedelta(minutes=1)
        scheduled.save(update_fields=["publish_at", "updated_at"])
        future_post = Post.objects.create(
            author=self.author,
            body="Still scheduled",
            post_type=Post.PostType.TRAINING_UPDATE,
            status=Post.Status.SCHEDULED,
            publish_at=timezone.now() + timedelta(days=3),
        )

        call_command("publish_scheduled_posts")
        scheduled.refresh_from_db()
        future_post.refresh_from_db()
        self.assertEqual(scheduled.status, Post.Status.PUBLISHED)
        self.assertIsNone(scheduled.publish_at)
        self.assertEqual(future_post.status, Post.Status.SCHEDULED)

    def test_scheduling_requires_a_future_publish_time(self):
        response = self.client.post(
            reverse("posts:post_create"),
            {
                "body": "Post without a schedule time",
                "post_type": Post.PostType.TRAINING_UPDATE,
                "visibility": Post.Visibility.PUBLIC,
                "status": Post.Status.SCHEDULED,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("publish_at", response.context["form"].errors)
        self.assertFalse(Post.objects.filter(author=self.author).exists())

    def test_archive_and_highlight_controls_are_owner_only(self):
        post = Post.objects.create(
            author=self.author,
            body="Published post",
            post_type=Post.PostType.TRAINING_UPDATE,
            status=Post.Status.PUBLISHED,
        )

        response = self.client.post(
            reverse("posts:post_feature_toggle", args=[post.pk])
        )
        post.refresh_from_db()
        self.assertEqual(response.status_code, 302)
        self.assertTrue(post.is_featured)

        self.client.post(reverse("posts:post_archive_toggle", args=[post.pk]))
        post.refresh_from_db()
        self.assertEqual(post.status, Post.Status.ARCHIVED)

        other_post = Post.objects.create(
            author=self.other,
            body="Not yours",
            post_type=Post.PostType.TRAINING_UPDATE,
            status=Post.Status.PUBLISHED,
        )
        response = self.client.post(
            reverse("posts:post_feature_toggle", args=[other_post.pk])
        )
        self.assertEqual(response.status_code, 404)

    def test_public_post_has_external_share_composers(self):
        post = Post.objects.create(
            author=self.author,
            body="A public training update",
            post_type=Post.PostType.TRAINING_UPDATE,
            status=Post.Status.PUBLISHED,
            visibility=Post.Visibility.PUBLIC,
        )
        response = self.client.get(reverse("posts:post_detail", args=[post.pk]))
        self.assertContains(response, "Share this post")
        self.assertContains(response, "linkedin.com/sharing/share-offsite")
