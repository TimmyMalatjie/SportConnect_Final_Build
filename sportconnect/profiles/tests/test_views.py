from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from music.models import MusicPlaylist
from profiles.models import Profile
from privacy.models import PrivacySetting

User = get_user_model()


class ProfileViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("profile-owner", password="pw-12345-test")
        cls.other_user = User.objects.create_user(
            "profile-other", password="pw-12345-test"
        )

    def test_profile_detail_uses_slug_and_offers_owner_edit_action(self):
        self.client.force_login(self.user)

        response = self.client.get(
            reverse(
                "profiles:profile_detail",
                kwargs={"slug": self.user.profile.slug},
            )
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse("profiles:profile_update"))
        self.assertTemplateUsed(response, "profiles/profile_detail.html")

    def test_user_can_update_their_profile_and_account_name(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("profiles:profile_update"),
            {
                "first_name": "Ari",
                "last_name": "Runner",
                "location": "Cape Town",
                "bio": "Distance runner.",
            },
        )

        self.assertRedirects(
            response,
            reverse(
                "profiles:profile_detail",
                kwargs={"slug": self.user.profile.slug},
            ),
        )
        self.user.refresh_from_db()
        self.user.profile.refresh_from_db()
        self.assertEqual(self.user.first_name, "Ari")
        self.assertEqual(self.user.last_name, "Runner")
        self.assertEqual(self.user.profile.location, "Cape Town")
        self.assertEqual(self.user.profile.bio, "Distance runner.")

    def test_profile_update_is_scoped_to_logged_in_user(self):
        self.client.force_login(self.user)

        self.client.post(
            reverse("profiles:profile_update"),
            {
                "first_name": "Changed",
                "last_name": "",
                "location": "Durban",
                "bio": "My profile",
            },
        )

        self.other_user.refresh_from_db()
        self.assertEqual(self.other_user.first_name, "")
        self.assertEqual(self.other_user.profile.location, "")
        self.assertEqual(Profile.objects.filter(user=self.other_user).count(), 1)

    def test_profile_edit_requires_login(self):
        edit_url = reverse("profiles:profile_update")

        response = self.client.get(edit_url)

        self.assertRedirects(
            response,
            f"{reverse('accounts:login')}?next={edit_url}",
            fetch_redirect_response=False,
        )

    def test_profile_shows_only_featured_playlists_visible_to_viewer(self):
        MusicPlaylist.objects.create(
            owner=self.user,
            name="Public run mix",
            visibility=MusicPlaylist.Visibility.PUBLIC,
        )
        MusicPlaylist.objects.create(
            owner=self.user,
            name="Private run mix",
            visibility=MusicPlaylist.Visibility.PRIVATE,
        )

        response = self.client.get(
            reverse("profiles:profile_detail", kwargs={"slug": self.user.profile.slug})
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "My Workout Playlists")
        self.assertContains(response, "Public run mix")
        self.assertNotContains(response, "Private run mix")

    def test_profile_hides_location_when_location_visibility_is_private(self):
        self.user.profile.location = "Cape Town"
        self.user.profile.save()
        PrivacySetting.objects.create(
            user=self.user,
            visibility="public",
            location_sharing="approximate",
            content_visibility_categories={"location": "private"},
        )

        response = self.client.get(
            reverse("profiles:profile_detail", kwargs={"slug": self.user.profile.slug})
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Cape Town")
        self.assertContains(response, '"@type": "Person"')
        self.assertNotContains(response, '"addressLocality"')

    def test_private_profile_is_not_indexed_or_given_public_schema(self):
        PrivacySetting.objects.create(
            user=self.user,
            visibility="private",
        )

        response = self.client.get(
            reverse("profiles:profile_detail", kwargs={"slug": self.user.profile.slug})
        )

        self.assertContains(response, '<meta name="robots" content="noindex,nofollow">')
        self.assertNotContains(response, "application/ld+json")

    def test_hidden_achievements_are_not_in_profile_structured_data(self):
        self.user.profile.achievements.create(
            title="Hidden achievement",
            achieved_on="2025-01-01",
        )
        PrivacySetting.objects.create(
            user=self.user,
            visibility="public",
            hidden_profile_sections=["achievements"],
        )

        response = self.client.get(
            reverse("profiles:profile_detail", kwargs={"slug": self.user.profile.slug})
        )

        self.assertNotContains(response, "Hidden achievement")

    def test_my_stuff_aggregates_owned_resources(self):
        from events.models import Event
        from shop.models import Order, Product
        from decimal import Decimal

        self.client.force_login(self.user)
        Event.objects.create(
            title="My Event",
            event_type="social",
            organizer=self.user,
            starts_at="2030-01-01T10:00:00Z",
        )
        Product.objects.create(
            name="My Product",
            price_amount=Decimal("10.00"),
            seller=self.user,
        )

        response = self.client.get(reverse("profiles:my_stuff"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "profiles/my_stuff.html")
        sections = {s["title"]: s for s in response.context["sections"]}
        self.assertEqual(sections["Events I organize"]["count"], 1)
        self.assertEqual(sections["Products I sell"]["count"], 1)
        self.assertEqual(sections["My orders"]["count"], 0)
