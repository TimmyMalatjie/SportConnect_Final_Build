from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from locations.forms import LocationMapFilterForm
from locations.models import (
    City,
    Province,
    Route,
    SafetyRating,
    Suburb,
    Venue,
    VenueCheckIn,
    WeatherSnapshot,
)
from posts.models import Post
from privacy.models import PrivacySetting
from profiles.models import Profile

User = get_user_model()


class LocationsTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="runner1", password="pw")
        self.province = Province.objects.create(name="Gauteng")
        self.city = City.objects.create(name="Johannesburg", province=self.province)
        self.suburb = Suburb.objects.create(name="Sandton", city=self.city)
        self.venue = Venue.objects.create(
            name="Sandton Stadium", suburb=self.suburb,
            latitude=Decimal("-26.10757"), longitude=Decimal("28.05670"),
        )

    def test_province_slug_generated(self):
        self.assertEqual(self.province.slug, "gauteng")

    def test_city_unique_per_province(self):
        with self.assertRaises(Exception):
            City.objects.create(name="Johannesburg", province=self.province)

    def test_venue_str_is_name(self):
        self.assertEqual(str(self.venue), "Sandton Stadium")

    def test_venue_checkin_records_user_and_venue(self):
        checkin = VenueCheckIn.objects.create(user=self.user, venue=self.venue)
        self.assertEqual(checkin.venue, self.venue)
        self.assertEqual(checkin.user, self.user)

    def _rating_for(self, target, user, rating, comment=""):
        from django.contrib.contenttypes.models import ContentType

        return SafetyRating.objects.create(
            content_type=ContentType.objects.get_for_model(target),
            object_id=target.pk,
            user=user,
            rating=rating,
            comment=comment,
        )

    def test_route_safety_rating_one_per_user_per_route(self):
        route = Route.objects.create(name="Emmarentia Loop", owner=self.user)
        self._rating_for(route, self.user, 4)
        with self.assertRaises(Exception):
            self._rating_for(route, self.user, 5)

    def test_route_safety_ratings_reverse_relation(self):
        route = Route.objects.create(name="Emmarentia Loop", owner=self.user)
        self._rating_for(route, self.user, 4)
        self.assertEqual(route.safety_ratings.count(), 1)

    def test_suburb_safety_ratings_reverse_relation(self):
        self._rating_for(self.suburb, self.user, 5)
        self.suburb.refresh_from_db()
        self.assertEqual(self.suburb.safety_ratings.count(), 1)

    def test_weather_snapshot_records_temperature(self):
        snapshot = WeatherSnapshot.objects.create(
            venue=self.venue, temperature_c=Decimal("22.5"), condition="Sunny"
        )
        self.assertEqual(snapshot.temperature_c, Decimal("22.5"))

    def test_area_safety_rating_is_updated_by_user(self):
        self.client.force_login(self.user)
        url = reverse("locations:area_safety_rating", args=[self.suburb.pk])

        response = self.client.post(url, {"rating": "4", "comment": "Well lit"})
        self.assertRedirects(response, reverse("locations:suburb_detail", args=[self.suburb.pk]))
        response = self.client.post(url, {"rating": "3", "comment": "Busy road"})

        self.assertEqual(self.suburb.safety_ratings.count(), 1)
        rating = self.suburb.safety_ratings.get(user=self.user)
        self.assertEqual(rating.rating, 3)
        self.assertEqual(rating.comment, "Busy road")


class MapExplorerTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="map_runner", password="pw")
        self.viewer = User.objects.create_user(username="map_viewer", password="pw")
        self.client.force_login(self.viewer)

    def _create_post(self, name, latitude, longitude, visibility=Post.Visibility.PUBLIC):
        return Post.objects.create(
            author=self.user,
            body=name,
            post_type=Post.PostType.TRAINING_UPDATE,
            visibility=visibility,
            latitude=Decimal(str(latitude)),
            longitude=Decimal(str(longitude)),
            place_name=name,
        )

    def test_radius_map_shows_only_nearby_public_posts(self):
        nearby = self._create_post("nearby route", -26.11, 28.056)
        self._create_post("far route", -26.30, 28.056)
        self._create_post(
            "private route", -26.11, 28.056, visibility=Post.Visibility.PRIVATE
        )

        response = self.client.get(
            reverse("locations:map_explorer"),
            {
                "latitude": "-26.10757",
                "longitude": "28.05670",
                "radius_km": "5",
                "kind": "posts",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [item["title"] for item in response.context["map_items"]],
            [f"Post by {self.user.username}"],
        )
        self.assertEqual(response.context["map_items"][0]["url"], nearby.get_absolute_url())

    def test_radius_requires_both_coordinates(self):
        form = LocationMapFilterForm({"latitude": "-26.1", "radius_km": "5"})

        self.assertFalse(form.is_valid())
        self.assertIn("Enter both latitude and longitude", str(form.non_field_errors()))

    def test_nearby_profile_requires_public_approximate_location(self):
        profile, _ = Profile.objects.get_or_create(
            user=self.user, defaults={"location": "Johannesburg"}
        )
        profile.location = "Johannesburg"
        profile.save(update_fields=["location"])
        setting, _ = PrivacySetting.objects.get_or_create(user=self.user)
        setting.visibility = "public"
        setting.location_sharing = "approximate"
        setting.content_visibility_categories = {"location": "public"}
        setting.save()

        response = self.client.get(
            reverse("locations:map_explorer"), {"city": "Johannesburg"}
        )
        self.assertEqual(response.context["nearby_profiles"], [profile])

        setting.hidden_profile_sections = ["location"]
        setting.save(update_fields=["hidden_profile_sections", "updated_at"])
        response = self.client.get(
            reverse("locations:map_explorer"), {"city": "Johannesburg"}
        )
        self.assertEqual(response.context["nearby_profiles"], [])
