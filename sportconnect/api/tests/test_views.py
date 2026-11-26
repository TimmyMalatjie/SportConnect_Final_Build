import json

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from api.models import ApiKey, WebhookEndpoint
from jobs.models import JobListing


User = get_user_model()


class ApiManagementViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="api_owner", password="pw")
        self.other_user = User.objects.create_user(username="other_api", password="pw")
        self.client.force_login(self.user)

    def test_api_key_list_uses_prefix_and_owner_can_revoke(self):
        api_key = ApiKey.objects.create(
            owner=self.user,
            name="Integration",
            key_prefix="abcdefgh",
            key_hash="not-the-secret",
        )

        listing = self.client.get(reverse("api:apikey_list"))

        self.assertEqual(listing.status_code, 200)
        self.assertContains(listing, "abcdefgh...")
        self.assertNotContains(listing, "not-the-secret")
        response = self.client.post(
            reverse("api:apikey_revoke", kwargs={"public_id": api_key.public_id})
        )
        self.assertRedirects(response, reverse("api:apikey_list"))
        api_key.refresh_from_db()
        self.assertFalse(api_key.is_active)

    def test_api_key_cannot_be_revoked_by_another_user(self):
        api_key = ApiKey.objects.create(
            owner=self.user,
            name="Integration",
            key_prefix="abcdefgh",
            key_hash="not-the-secret",
        )
        self.client.force_login(self.other_user)

        response = self.client.post(
            reverse("api:apikey_revoke", kwargs={"public_id": api_key.public_id})
        )

        self.assertEqual(response.status_code, 404)
        api_key.refresh_from_db()
        self.assertTrue(api_key.is_active)

    def test_webhook_endpoint_owner_can_create_update_and_delete(self):
        create_response = self.client.post(
            reverse("api:webhookendpoint_create"),
            {
                "url": "https://example.com/hook",
                "description": "Training updates",
                "is_active": "on",
                "subscribed_events": "training.created, training.updated",
            },
        )
        self.assertRedirects(
            create_response, reverse("api:webhookendpoint_list")
        )
        endpoint = WebhookEndpoint.objects.get(owner=self.user)
        self.assertEqual(
            endpoint.subscribed_events,
            ["training.created", "training.updated"],
        )

        form_response = self.client.get(
            reverse("api:webhookendpoint_update", kwargs={"pk": endpoint.pk})
        )
        self.assertEqual(form_response.status_code, 200)
        self.assertContains(form_response, "training.created, training.updated")

        update_response = self.client.post(
            reverse("api:webhookendpoint_update", kwargs={"pk": endpoint.pk}),
            {
                "url": "https://example.com/updated",
                "description": "Updated endpoint",
                "is_active": "on",
                "subscribed_events": "training.deleted",
            },
        )
        self.assertRedirects(
            update_response, reverse("api:webhookendpoint_list")
        )
        endpoint.refresh_from_db()
        self.assertEqual(endpoint.url, "https://example.com/updated")
        self.assertEqual(endpoint.subscribed_events, ["training.deleted"])

        delete_response = self.client.post(
            reverse("api:webhookendpoint_delete", kwargs={"pk": endpoint.pk})
        )
        self.assertRedirects(
            delete_response, reverse("api:webhookendpoint_list")
        )
        self.assertFalse(WebhookEndpoint.objects.filter(pk=endpoint.pk).exists())

    def test_public_job_endpoint_uses_optional_employer(self):
        JobListing.objects.create(
            poster=self.user,
            title="Coach",
            listing_type=JobListing.ListingType.JOB,
            status=JobListing.Status.ACTIVE,
            description="Coach athletes",
        )

        response = self.client.get(reverse("api:public_jobs"))

        self.assertEqual(response.status_code, 200)
        payload = json.loads(response.content)
        self.assertEqual(payload["results"][0]["organization"], None)


class EndpointDirectoryViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="dir_user", password="pw")
        self.client.force_login(self.user)

    def test_directory_lists_endpoints(self):
        response = self.client.get(reverse("api:endpoint_directory"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "api/v1/posts/")
        self.assertContains(response, "releases:releasenote_list")

    def test_directory_requires_login(self):
        self.client.logout()
        response = self.client.get(reverse("api:endpoint_directory"))
        self.assertEqual(response.status_code, 302)
