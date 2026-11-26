from django.test import SimpleTestCase

from wearables.providers import get_wearable_client, is_provider_supported
from wearables.providers.garmin import GarminClient, map_garmin_activity


class GarminProviderTests(SimpleTestCase):
    def test_garmin_is_registered(self):
        self.assertTrue(is_provider_supported("garmin"))
        client = get_wearable_client("garmin")
        self.assertIsInstance(client, GarminClient)

    def test_unconfigured_without_credentials(self):
        client = GarminClient(client_id="", client_secret="")
        self.assertFalse(client.configured)

    def test_authorize_url_requires_credentials(self):
        client = GarminClient(client_id="", client_secret="")
        with self.assertRaises(Exception):
            client.authorize_url("https://example.com/cb", "state1")

    def test_map_garmin_activity_fields(self):
        payload = {
            "activityId": 12345,
            "activityName": "Morning Run",
            "summary": {
                "activityId": 12345,
                "activityName": "Morning Run",
                "activityType": "running",
                "startTimeInSeconds": 1700000000,
                "durationInSeconds": 1800,
                "distanceInMeters": 5000,
                "activeKilocalories": 320,
                "averageHRInBeatsPerMinute": 150,
                "maxHRInBeatsPerMinute": 175,
            },
        }
        mapped = map_garmin_activity(payload)
        self.assertEqual(mapped["external_id"], "12345")
        self.assertEqual(mapped["name"], "Morning Run")
        self.assertEqual(mapped["activity_type"], "running")
        self.assertEqual(mapped["duration_seconds"], 1800)
        self.assertEqual(mapped["distance_m"], 5000)
        self.assertEqual(mapped["calories"], 320)
        self.assertEqual(mapped["average_heart_rate"], 150)
        self.assertIsNotNone(mapped["started_at"])

    def test_map_garmin_activity_tolerates_sparse_payload(self):
        mapped = map_garmin_activity({})
        self.assertEqual(mapped["external_id"], "")
        self.assertIsNone(mapped["started_at"])
