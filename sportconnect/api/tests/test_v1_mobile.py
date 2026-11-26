import json

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from bookings.models import Service
from events.models import Event
from messaging.models import Conversation
from messaging.services import create_conversation

User = get_user_model()


class ApiV1MobileSurfaceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="api_user", password="pw")
        self.other = User.objects.create_user(username="api_other", password="pw")
        self.client.force_login(self.user)

    def test_me_includes_roles(self):
        response = self.client.get(reverse("api:api_me"))
        self.assertEqual(response.status_code, 200)
        payload = json.loads(response.content)
        self.assertIn("athlete", payload["roles"])
        self.assertEqual(payload["signup_role"], "athlete")

    def test_bookings_requires_auth(self):
        self.client.logout()
        response = self.client.get(reverse("api:api_bookings"))
        self.assertEqual(response.status_code, 401)

    def test_bookings_list_empty_ok(self):
        response = self.client.get(reverse("api:api_bookings"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(json.loads(response.content)["count"], 0)

    def test_create_booking_via_api(self):
        from django.utils import timezone
        from datetime import timedelta

        service = Service.objects.create(
            owner=self.other, name="Session", duration_minutes=30
        )
        starts = (timezone.now() + timedelta(days=1)).replace(
            hour=10, minute=0, second=0, microsecond=0
        )
        response = self.client.post(
            reverse("api:api_bookings"),
            data=json.dumps(
                {"service_id": service.pk, "starts_at": starts.isoformat()}
            ),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        payload = json.loads(response.content)
        self.assertEqual(payload["status"], "pending")

    def test_create_booking_rejects_own_service(self):
        service = Service.objects.create(owner=self.user, name="Mine")
        from django.utils import timezone
        from datetime import timedelta

        starts = (timezone.now() + timedelta(days=1)).isoformat()
        response = self.client.post(
            reverse("api:api_bookings"),
            data=json.dumps({"service_id": service.pk, "starts_at": starts}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 409)

    def test_teams_endpoint_returns_visible_teams(self):
        response = self.client.get(reverse("api:api_teams"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("results", json.loads(response.content))

    def test_events_endpoint_lists_published_only(self):
        from django.utils import timezone
        from datetime import timedelta

        Event.objects.create(
            organizer=self.other,
            title="Pub",
            event_type=Event.EventType.RACE,
            status=Event.Status.PUBLISHED,
            starts_at=timezone.now() + timedelta(days=2),
        )
        Event.objects.create(
            organizer=self.other,
            title="Draft",
            event_type=Event.EventType.RACE,
            status=Event.Status.DRAFT,
            starts_at=timezone.now() + timedelta(days=2),
        )
        response = self.client.get(reverse("api:api_events"))
        payload = json.loads(response.content)
        titles = [e["title"] for e in payload["results"]]
        self.assertIn("Pub", titles)
        self.assertNotIn("Draft", titles)

    def test_event_rsvp_via_api(self):
        from django.utils import timezone
        from datetime import timedelta

        event = Event.objects.create(
            organizer=self.other,
            title="Meetup",
            slug="meetup-1",
            event_type=Event.EventType.SOCIAL,
            status=Event.Status.PUBLISHED,
            starts_at=timezone.now() + timedelta(days=2),
        )
        response = self.client.post(
            reverse("api:api_event_rsvp", kwargs={"slug": "meetup-1"}),
            data="{}",
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(json.loads(response.content)["status"], "going")

    def test_conversations_list_and_message_send(self):
        conv = create_conversation("direct", self.user, [self.other])
        list_resp = self.client.get(reverse("api:api_conversations"))
        self.assertEqual(list_resp.status_code, 200)
        convs = json.loads(list_resp.content)["results"]
        self.assertEqual(len(convs), 1)
        conv_id = convs[0]["id"]

        msg_resp = self.client.post(
            reverse(
                "api:api_conversation_messages",
                kwargs={"public_id": conv.public_id},
            ),
            data=json.dumps({"body": "hello via api"}),
            content_type="application/json",
        )
        self.assertEqual(msg_resp.status_code, 201, msg_resp.content)
        self.assertEqual(json.loads(msg_resp.content)["body"], "hello via api")

        get_resp = self.client.get(
            reverse(
                "api:api_conversation_messages",
                kwargs={"public_id": conv.public_id},
            )
        )
        self.assertEqual(get_resp.status_code, 200)
        msgs = json.loads(get_resp.content)["results"]
        self.assertEqual(msgs[-1]["body"], "hello via api")

    def test_non_participant_cannot_read_conversation(self):
        outsider = User.objects.create_user(username="outsider", password="pw")
        conv = create_conversation("direct", self.other, [outsider])
        response = self.client.get(
            reverse(
                "api:api_conversation_messages",
                kwargs={"public_id": conv.public_id},
            )
        )
        self.assertEqual(response.status_code, 403)

    def test_workouts_endpoint(self):
        response = self.client.get(reverse("api:api_workouts"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("results", json.loads(response.content))
        self.client.logout()
        self.assertEqual(
            self.client.get(reverse("api:api_workouts")).status_code, 401
        )

    def test_challenges_endpoint(self):
        response = self.client.get(reverse("api:api_challenges"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("results", json.loads(response.content))

    def test_payments_endpoint_lists_own_payments(self):
        from decimal import Decimal

        from payments.models import Payment

        Payment.objects.create(
            payer=self.user, amount=Decimal("100.00"),
            purpose=Payment.Purpose.OTHER, status=Payment.Status.PAID,
        )
        Payment.objects.create(
            payer=self.other, payee=self.user, amount=Decimal("50.00"),
            purpose=Payment.Purpose.OTHER, status=Payment.Status.PAID,
        )
        Payment.objects.create(
            payer=self.other, amount=Decimal("999.00"),
            purpose=Payment.Purpose.OTHER, status=Payment.Status.PAID,
        )
        response = self.client.get(reverse("api:api_payments"))
        self.assertEqual(response.status_code, 200)
        results = json.loads(response.content)["results"]
        self.assertEqual(len(results), 2)
        roles = {r["role"] for r in results}
        self.assertEqual(roles, {"payer", "payee"})

    def test_health_shares_endpoint(self):
        response = self.client.get(reverse("api:api_health_shares"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("results", json.loads(response.content))
