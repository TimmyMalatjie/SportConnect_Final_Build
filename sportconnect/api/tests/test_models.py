from django.contrib.auth import get_user_model
from django.test import TestCase

from api.models import WebhookDelivery, WebhookEndpoint
from api.services import create_api_key, create_webhook_endpoint, queue_webhook_event

User = get_user_model()


class ApiTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="apiuser", password="pw")

    def test_create_api_key(self):
        key = create_api_key(self.user, "Test key")
        self.assertTrue(key.key_prefix)
        self.assertTrue(key.key_hash)
        self.assertTrue(hasattr(key, "raw_key"))

    def test_webhook_queue(self):
        endpoint = create_webhook_endpoint(self.user, "https://example.com/hook", subscribed_events=["event.test"])
        deliveries = queue_webhook_event("event.test", {"a": 1}, owner=self.user)
        self.assertEqual(len(deliveries), 1)
        self.assertEqual(deliveries[0].event_type, "event.test")

    def test_public_endpoints(self):
        resp = self.client.get("/api/v1/health/")
        self.assertEqual(resp.status_code, 200)
