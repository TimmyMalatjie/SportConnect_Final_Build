from django.test import TestCase

from core.geo import bounding_box, geo_radius_q, geo_radius_prefilter
from locations.models import City, Province, Suburb, Venue


class BoundingBoxTests(TestCase):
    def test_box_around_point(self):
        min_lat, max_lat, min_lng, max_lng = bounding_box(-26.2, 28.0, 10)
        self.assertLess(min_lat, -26.2)
        self.assertGreater(max_lat, -26.2)
        self.assertLess(min_lng, 28.0)
        self.assertGreater(max_lng, 28.0)
        # ~10km latitude span
        self.assertAlmostEqual(max_lat - min_lat, 20 / 111.32, places=3)

    def test_antimeridian_skips_longitude(self):
        min_lat, max_lat, min_lng, max_lng = bounding_box(0, 179.9, 50)
        self.assertIsNone(min_lng)
        self.assertIsNone(max_lng)

    def test_poles_clamped(self):
        _, max_lat, _, _ = bounding_box(89.9, 0, 50)
        self.assertLessEqual(max_lat, 90.0)


class GeoRadiusPrefilterTests(TestCase):
    def setUp(self):
        province = Province.objects.create(name="Gauteng")
        city = City.objects.create(name="Johannesburg", province=province)
        suburb = Suburb.objects.create(name="Sandton", city=city)
        Venue.objects.create(
            name="Near", suburb=suburb,
            latitude=-26.20, longitude=28.00,
        )
        Venue.objects.create(
            name="Far", suburb=suburb,
            latitude=-33.92, longitude=18.42,
        )
        Venue.objects.create(name="NoGeo", suburb=suburb)

    def test_prefilter_keeps_nearby_only(self):
        qs = geo_radius_prefilter(
            Venue.objects.all(), -26.20, 28.00, 25
        )
        names = set(qs.values_list("name", flat=True))
        self.assertEqual(names, {"Near"})

    def test_q_object_combines_with_or(self):
        q = geo_radius_q(-26.2, 28.0, 25) | geo_radius_q(
            -26.2, 28.0, 25,
            lat_field="venue__latitude", lng_field="venue__longitude",
        )
        self.assertIsNotNone(q)
