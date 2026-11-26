from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from posts.models import Comment, Post
from posts.services import add_comment

User = get_user_model()


class CommentCrudTests(TestCase):
    def setUp(self):
        self.author = User.objects.create_user(username="postauthor", password="pw")
        self.commenter = User.objects.create_user(username="commenter", password="pw")
        self.stranger = User.objects.create_user(username="stranger", password="pw")
        self.post = Post.objects.create(
            author=self.author,
            body="Race day!",
            post_type=Post.PostType.TRAINING_UPDATE,
            status=Post.Status.PUBLISHED,
        )
        self.comment = add_comment(self.commenter, self.post, "Looking good!")

    def test_commenter_can_edit_own_comment(self):
        self.client.force_login(self.commenter)
        response = self.client.post(
            reverse("posts:comment_update", kwargs={"pk": self.comment.pk}),
            {"body": "Edited comment"},
        )
        self.assertEqual(response.status_code, 302)
        self.comment.refresh_from_db()
        self.assertEqual(self.comment.body, "Edited comment")
        self.assertIsNotNone(self.comment.edited_at)

    def test_stranger_cannot_edit_comment(self):
        self.client.force_login(self.stranger)
        response = self.client.post(
            reverse("posts:comment_update", kwargs={"pk": self.comment.pk}),
            {"body": "Hijacked"},
        )
        self.assertEqual(response.status_code, 403)
        self.comment.refresh_from_db()
        self.assertEqual(self.comment.body, "Looking good!")

    def test_commenter_can_delete_own_comment(self):
        self.client.force_login(self.commenter)
        response = self.client.post(
            reverse("posts:comment_delete", kwargs={"pk": self.comment.pk})
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Comment.objects.filter(pk=self.comment.pk).exists())

    def test_delete_requires_post(self):
        self.client.force_login(self.commenter)
        response = self.client.get(
            reverse("posts:comment_delete", kwargs={"pk": self.comment.pk})
        )
        self.assertEqual(response.status_code, 405)
