from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from connections.services import follow_target
from notifications.models import Notification
from posts.models import Post
from taxonomy.models import Hashtag

User = get_user_model()


class TopicNotificationTests(TestCase):
    def setUp(self):
        self.author = User.objects.create_user(username="topic_author", password="pw")
        self.follower = User.objects.create_user(username="topic_follower", password="pw")
        self.hashtag = Hashtag.objects.create(name="topic_test")
        follow_target(self.follower, self.hashtag)

    def test_public_post_notifies_followers_of_its_hashtag(self):
        self.client.force_login(self.author)

        response = self.client.post(
            reverse("posts:post_create"),
            {
                "body": "Finished a steady training session.",
                "post_type": "training_update",
                "visibility": "public",
                "hashtags_text": "#topic_test",
            },
        )

        self.assertEqual(response.status_code, 302)
        notification = Notification.objects.get(
            recipient=self.follower,
            kind=Notification.Kind.TOPIC,
        )
        self.assertIn("/posts/", notification.url)

    def test_private_post_does_not_notify_unconnected_topic_followers(self):
        self.client.force_login(self.author)

        response = self.client.post(
            reverse("posts:post_create"),
            {
                "body": "Private training update.",
                "post_type": "training_update",
                "visibility": "private",
                "hashtags_text": "#topic_test",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            Post.objects.filter(
                author=self.author, visibility=Post.Visibility.PRIVATE
            ).exists()
        )
        self.assertFalse(
            Notification.objects.filter(
                recipient=self.follower,
                kind=Notification.Kind.TOPIC,
            ).exists()
        )
