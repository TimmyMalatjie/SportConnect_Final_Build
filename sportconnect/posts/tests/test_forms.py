from django.contrib.auth import get_user_model
from django.test import TestCase

from posts.forms import PostForm
from taxonomy.models import Hashtag, Interest

User = get_user_model()


class PostFormHashtagTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="poster", password="pw")
        Hashtag.objects.get_or_create(name="Running")
        Hashtag.objects.get_or_create(name="recovery")

    def _form(self, **overrides):
        data = {
            "body": "test post",
            "post_type": "progress",
            "visibility": "public",
            "status": "published",
        }
        data.update(overrides)
        return PostForm(data, user=self.user)

    def test_existing_hashtags_pass_case_insensitive(self):
        form = self._form(hashtags_text="#RUNNING #recovery")
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(
            form.cleaned_data["hashtags_text"], ["Running", "recovery"]
        )

    def test_unknown_hashtag_rejected(self):
        form = self._form(hashtags_text="#Running #ghosttag")
        self.assertFalse(form.is_valid())
        self.assertIn("hashtags_text", form.errors)
        self.assertIn("ghosttag", form.errors["hashtags_text"][0])

    def test_invalid_hashtag_characters_rejected(self):
        form = self._form(hashtags_text="#bad-tag!")
        self.assertFalse(form.is_valid())
        self.assertIn("hashtags_text", form.errors)


class PostFormTopicTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="poster2", password="pw")
        Interest.objects.get_or_create(
            name="Endurance", defaults={"category": "fitness_goal"}
        )

    def test_topic_choices_are_interest_names(self):
        form = PostForm(user=self.user)
        values = [value for value, _ in form.fields["topic"].choices]
        self.assertIn("Endurance", values)
        self.assertIn("", values)

    def test_topic_accepts_interest_name(self):
        form = PostForm(
            {
                "body": "test post",
                "post_type": "progress",
                "visibility": "public",
                "status": "published",
                "topic": "Endurance",
            },
            user=self.user,
        )
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["topic"], "Endurance")
