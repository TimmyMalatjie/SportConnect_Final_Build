from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from posts.models import Comment, Reaction
from videos.models import Reel

User = get_user_model()


class ReelTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("reeler", password="pw-12345")
        cls.other = User.objects.create_user("fan", password="pw-12345")
        cls.reel = Reel.objects.create(uploader=cls.user, caption="Nice kick")
        cls.reel.mark_published()

    def test_detail_increments_view_count(self):
        url = reverse("videos:reel_detail", kwargs={"pk": self.reel.pk})
        self.client.force_login(self.other)
        self.client.get(url)
        self.reel.refresh_from_db()
        self.assertEqual(self.reel.view_count, 1)

    def test_like_toggle(self):
        self.client.force_login(self.other)
        url = reverse("videos:reel_like", kwargs={"pk": self.reel.pk})
        self.client.post(url)
        self.assertTrue(
            Reaction.objects.filter(user=self.other, object_id=self.reel.pk).exists()
        )
        self.client.post(url)
        self.assertFalse(
            Reaction.objects.filter(user=self.other, object_id=self.reel.pk).exists()
        )

    def test_comment(self):
        self.client.force_login(self.other)
        url = reverse("videos:reel_comment", kwargs={"pk": self.reel.pk})
        self.client.post(url, {"body": "Great reel!"})
        self.assertTrue(Comment.objects.filter(object_id=self.reel.pk).exists())

    def test_delete_requires_owner(self):
        self.client.force_login(self.other)
        url = reverse("videos:reel_delete", kwargs={"pk": self.reel.pk})
        response = self.client.post(url)
        self.assertEqual(response.status_code, 403)
        self.client.force_login(self.user)
        self.client.post(url)
        self.assertFalse(Reel.objects.filter(pk=self.reel.pk).exists())

    def test_list_shows_published(self):
        Reel.objects.create(uploader=self.user, caption="Draft reel")
        self.client.force_login(self.other)
        response = self.client.get(reverse("videos:reel_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Nice kick")
        self.assertNotContains(response, "Draft reel")
