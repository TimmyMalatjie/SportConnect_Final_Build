from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from connections.models import Follow
from taxonomy.models import Hashtag, Interest, Sport, UserInterest

User = get_user_model()


class SportTests(TestCase):
    def test_seeded_catalog_includes_more_than_forty_sports(self):
        self.assertGreaterEqual(Sport.objects.count(), 40)

    def test_sport_save_generates_slug(self):
        sport = Sport.objects.create(name="Test Trail Running")
        self.assertEqual(sport.slug, "test-trail-running")

    def test_sport_name_is_unique(self):
        Sport.objects.create(name="Test Running")
        with self.assertRaises(Exception):
            Sport.objects.create(name="Test Running")


class InterestTests(TestCase):
    def test_interest_save_generates_slug(self):
        interest = Interest.objects.create(name="Test Nutrition")
        self.assertEqual(interest.slug, "test-nutrition")


class UserInterestTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="athlete1", password="pw")
        self.interest = Interest.objects.create(name="Test Recovery")

    def test_user_interest_unique_per_user_interest(self):
        UserInterest.objects.create(user=self.user, interest=self.interest)
        with self.assertRaises(Exception):
            UserInterest.objects.create(user=self.user, interest=self.interest)

    def test_user_interest_allows_different_users(self):
        other = User.objects.create_user(username="athlete2", password="pw")
        UserInterest.objects.create(user=self.user, interest=self.interest)
        UserInterest.objects.create(user=other, interest=self.interest)
        self.assertEqual(UserInterest.objects.count(), 2)

    def test_user_can_manage_profile_interests(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("taxonomy:my_interests"),
            {"interest": self.interest.pk, "sport": ""},
        )

        self.assertRedirects(response, reverse("taxonomy:my_interests"))
        user_interest = UserInterest.objects.get(user=self.user, interest=self.interest)
        response = self.client.post(
            reverse("taxonomy:user_interest_delete", args=[user_interest.pk])
        )
        self.assertRedirects(response, reverse("taxonomy:my_interests"))
        self.assertFalse(UserInterest.objects.filter(user=self.user).exists())


class InterestFollowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="interest_user", password="pw")
        self.interest = Interest.objects.create(name="Test Hydration")

    def test_user_can_follow_and_unfollow_interest_from_detail(self):
        self.client.force_login(self.user)
        follow_url = reverse("taxonomy:interest_follow", args=[self.interest.pk])
        unfollow_url = reverse("taxonomy:interest_unfollow", args=[self.interest.pk])

        response = self.client.post(follow_url)
        self.assertRedirects(response, self.interest.get_absolute_url())
        self.assertTrue(
            UserInterest.objects.filter(
                user=self.user, interest=self.interest, sport__isnull=True
            ).exists()
        )

        # Following again is idempotent
        self.client.post(follow_url)
        self.assertEqual(
            UserInterest.objects.filter(user=self.user, interest=self.interest).count(),
            1,
        )

        response = self.client.post(unfollow_url)
        self.assertRedirects(response, self.interest.get_absolute_url())
        self.assertFalse(
            UserInterest.objects.filter(user=self.user, interest=self.interest).exists()
        )

    def test_anonymous_cannot_follow_interest(self):
        response = self.client.post(
            reverse("taxonomy:interest_follow", args=[self.interest.pk])
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login", response.url)
        self.assertFalse(UserInterest.objects.exists())


class HashtagTests(TestCase):
    def test_hashtag_str_includes_hash(self):
        tag = Hashtag.objects.create(name="marathon")
        self.assertEqual(str(tag), "#marathon")

    def test_user_can_follow_a_hashtag(self):
        user = User.objects.create_user(username="tag_runner", password="pw")
        tag = Hashtag.objects.create(name="marathon")
        self.client.force_login(user)

        response = self.client.post(reverse("taxonomy:hashtag_follow", args=[tag.pk]))

        self.assertRedirects(response, tag.get_absolute_url())
        self.assertTrue(Follow.objects.filter(user=user, object_id=tag.pk).exists())
