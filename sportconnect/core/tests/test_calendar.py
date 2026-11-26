from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from athletes.models import CompetitionEntry
from bookings.models import Booking, Service
from events.models import Event, EventRegistration
from profiles.models import Profile

User = get_user_model()


def _range():
    start = timezone.now() - timedelta(days=1)
    end = timezone.now() + timedelta(days=60)
    return start.isoformat(), end.isoformat()


def _feed(client, scope="mine", start=None, end=None, **params):
    if start is None or end is None:
        start, end = _range()
    query = {"scope": scope, "start": start, "end": end, **params}
    return client.get(reverse("core:calendar_feed"), query)


class CalendarPageTests(TestCase):
    def test_calendar_page_requires_login(self):
        response = self.client.get(reverse("core:calendar"))
        self.assertEqual(response.status_code, 302)

    def test_calendar_page_renders_for_user(self):
        user = User.objects.create_user(username="caluser", password="pw")
        self.client.force_login(user)
        response = self.client.get(reverse("core:calendar"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "sc-calendar")


class CalendarFeedTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="athlete1", password="pw")
        self.other = User.objects.create_user(username="organizer1", password="pw")
        self.future = timezone.now() + timedelta(days=10)

    def _event(self, **kwargs):
        defaults = {
            "organizer": self.other,
            "title": "Sunday trail run",
            "event_type": Event.EventType.RACE,
            "status": Event.Status.PUBLISHED,
            "starts_at": self.future,
        }
        defaults.update(kwargs)
        return Event.objects.create(**defaults)

    def test_feed_mine_requires_auth(self):
        response = _feed(self.client, scope="mine")
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response["Location"])

    def test_feed_discover_only_public(self):
        published = self._event()
        self._event(status=Event.Status.DRAFT, title="Secret draft")
        self.client.force_login(self.user)
        response = _feed(self.client, scope="discover")
        self.assertEqual(response.status_code, 200)
        titles = [item["title"] for item in response.json()]
        self.assertIn("Sunday trail run", titles)
        self.assertNotIn("Secret draft", titles)

    def test_feed_mine_includes_organized_event(self):
        event = self._event(organizer=self.user, title="My race")
        self.client.force_login(self.user)
        response = _feed(self.client)
        self.assertEqual(response.status_code, 200)
        items = response.json()
        mine = [i for i in items if i["extendedProps"]["kind"] == "organized"]
        self.assertEqual(len(mine), 1)
        self.assertEqual(mine[0]["id"], f"organized:{event.pk}")

    def test_feed_mine_dedupes_event_roles(self):
        event = self._event()
        EventRegistration.objects.create(
            event=event, user=self.user, status=EventRegistration.Status.GOING
        )
        profile = Profile.objects.get(user=self.user)
        CompetitionEntry.objects.create(
            profile=profile, event=event, status=CompetitionEntry.Status.REGISTERED
        )
        # Organizer role should win over competition and registration.
        event.organizer = self.user
        event.save(update_fields=["organizer"])
        self.client.force_login(self.user)
        response = _feed(self.client)
        event_items = [
            i for i in response.json() if i["id"].endswith(f":{event.pk}")
        ]
        self.assertEqual(len(event_items), 1)
        self.assertEqual(event_items[0]["extendedProps"]["kind"], "organized")

    def test_feed_mine_includes_booking_both_sides(self):
        service = Service.objects.create(
            owner=self.other, name="Physio session", duration_minutes=45
        )
        booking = Booking.objects.create(
            owner=self.user,
            service=service,
            starts_at=self.future,
            status=Booking.Status.CONFIRMED,
        )
        self.client.force_login(self.user)
        response = _feed(self.client)
        items = response.json()
        client_items = [
            i for i in items if i["extendedProps"]["kind"] == "booking"
        ]
        self.assertEqual(len(client_items), 1)
        self.assertIn("Physio session", client_items[0]["title"])
        self.assertIn("end", client_items[0])

        provider_client = Client()
        provider_client.force_login(self.other)
        response = provider_client.get(
            reverse("core:calendar_feed"),
            {"scope": "mine", "start": _range()[0], "end": _range()[1]},
        )
        provider_items = [
            i
            for i in response.json()
            if i["extendedProps"]["kind"] == "booking_provider"
        ]
        self.assertEqual(len(provider_items), 1)
        self.assertIn("athlete1", provider_items[0]["title"])

    def test_feed_mine_excludes_out_of_range(self):
        self._event(
            organizer=self.user,
            title="Far future race",
            starts_at=timezone.now() + timedelta(days=400),
        )
        self.client.force_login(self.user)
        response = _feed(self.client)
        titles = [i["title"] for i in response.json()]
        self.assertNotIn("Far future race", titles)

    def test_feed_unknown_scope_rejected(self):
        self.client.force_login(self.user)
        response = _feed(self.client, scope="bogus")
        self.assertEqual(response.status_code, 400)
