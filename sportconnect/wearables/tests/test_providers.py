from unittest import mock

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


class ProviderBackoffTests(SimpleTestCase):
    """request_with_backoff: 429/Retry-After, 5xx, and network retries."""

    def _response(self, status, headers=None):
        from unittest.mock import Mock

        resp = Mock()
        resp.status_code = status
        resp.headers = headers or {}
        return resp

    @mock.patch("wearables.providers.http.requests.request")
    def test_success_first_try(self, mock_request):
        from wearables.providers.http import request_with_backoff

        mock_request.return_value = self._response(200)
        resp = request_with_backoff("GET", "https://api.example.com/x", sleep=lambda s: None)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(mock_request.call_count, 1)

    @mock.patch("wearables.providers.http.requests.request")
    def test_429_honors_retry_after(self, mock_request):
        from wearables.providers.http import request_with_backoff

        mock_request.side_effect = [
            self._response(429, {"Retry-After": "7"}),
            self._response(200),
        ]
        sleeps = []
        resp = request_with_backoff(
            "GET", "https://api.example.com/x", sleep=sleeps.append
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(sleeps, [7.0])
        self.assertEqual(mock_request.call_count, 2)

    @mock.patch("wearables.providers.http.requests.request")
    def test_500_retries_then_returns_last_response(self, mock_request):
        from wearables.providers.http import request_with_backoff

        mock_request.side_effect = [self._response(503)] * 4
        resp = request_with_backoff(
            "GET", "https://api.example.com/x", max_retries=2,
            sleep=lambda s: None,
        )
        self.assertEqual(resp.status_code, 503)
        self.assertEqual(mock_request.call_count, 3)

    @mock.patch("wearables.providers.http.requests.request")
    def test_400_not_retried(self, mock_request):
        from wearables.providers.http import request_with_backoff

        mock_request.return_value = self._response(400)
        resp = request_with_backoff(
            "GET", "https://api.example.com/x", sleep=lambda s: None
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(mock_request.call_count, 1)

    @mock.patch("wearables.providers.http.requests.request")
    def test_network_error_retries_then_raises(self, mock_request):
        import requests as req

        from wearables.providers.http import request_with_backoff

        mock_request.side_effect = req.ConnectionError("down")
        with self.assertRaises(req.ConnectionError):
            request_with_backoff(
                "GET", "https://api.example.com/x", max_retries=1,
                sleep=lambda s: None,
            )
        self.assertEqual(mock_request.call_count, 2)
