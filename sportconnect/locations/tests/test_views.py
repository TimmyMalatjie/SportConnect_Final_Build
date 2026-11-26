from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.test import TestCase
from django.urls import reverse

from locations.models import Route, SafetyRating

User = get_user_model()


class RouteViewTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="route_owner", password="pw")
        self.other = User.objects.create_user(username="route_other", password="pw")
        self.route = Route.objects.create(name="Emmarentia Loop", owner=self.owner)

    def test_route_safety_rating_creates_rating(self):
        self.client.force_login(self.other)
        url = reverse("locations:route_safety_rating", args=[self.route.slug])

        response = self.client.post(url, {"rating": "4", "comment": "Quiet roads"})

        self.assertRedirects(response, self.route.get_absolute_url())
        rating = SafetyRating.objects.get(
            content_type=ContentType.objects.get_for_model(Route),
            object_id=self.route.pk,
        )
        self.assertEqual(rating.user, self.other)
        self.assertEqual(rating.rating, 4)
        self.assertEqual(rating.comment, "Quiet roads")

    def test_owner_can_delete_route(self):
        self.client.force_login(self.owner)
        url = reverse("locations:route_delete", args=[self.route.slug])

        response = self.client.post(url)

        self.assertRedirects(response, reverse("locations:route_list"))
        self.assertFalse(Route.objects.filter(pk=self.route.pk).exists())

    def test_non_owner_cannot_delete_route(self):
        self.client.force_login(self.other)
        url = reverse("locations:route_delete", args=[self.route.slug])

        response = self.client.post(url)

        self.assertEqual(response.status_code, 404)
        self.assertTrue(Route.objects.filter(pk=self.route.pk).exists())
