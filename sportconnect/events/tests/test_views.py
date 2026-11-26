from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from events.models import Event, EventRegistration
from teams.models import Team

User = get_user_model()


class EventViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="runner", password="pw")
        self.client.force_login(self.user)

    def test_event_create_saves(self):
        team = Team.objects.create(name="Sunday Runners", manager=self.user)
        response = self.client.post(
            reverse("events:event_create"),
            {
                "title": "Sunday Parkrun",
                "event_type": "social",
                "summary": "Easy 5k",
                "description": "",
                "visibility": "public",
                "starts_at": (timezone.now() + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M"),
                "ends_at": "",
                "team": team.pk,
                "venue": "",
                "capacity": "",
                "status": "published",
            },
        )
        self.assertEqual(response.status_code, 302)
        event = Event.objects.get(title="Sunday Parkrun")
        self.assertEqual(event.organizer, self.user)
        self.assertEqual(event.status, "published")
        self.assertEqual(event.team, team)

    def test_event_list_shows_published_and_own_drafts(self):
        Event.objects.create(
            title="My Draft Event",
            event_type=Event.EventType.SOCIAL,
            organizer=self.user,
            status=Event.Status.DRAFT,
            starts_at=timezone.now() + timedelta(days=1),
        )
        Event.objects.create(
            title="Live Event",
            event_type=Event.EventType.RACE,
            organizer=self.user,
            status=Event.Status.PUBLISHED,
            starts_at=timezone.now() + timedelta(days=1),
        )
        other = User.objects.create_user(username="other", password="pw")
        Event.objects.create(
            title="Someone Else Draft",
            event_type=Event.EventType.SOCIAL,
            organizer=other,
            status=Event.Status.DRAFT,
            starts_at=timezone.now() + timedelta(days=1),
        )
        response = self.client.get(reverse("events:event_list"))
        self.assertContains(response, "Live Event")
        self.assertContains(response, "My Draft Event")
        self.assertNotContains(response, "Someone Else Draft")

    def test_public_event_detail_has_structured_data(self):
        event = Event.objects.create(
            title="Community Trail Run",
            event_type=Event.EventType.RACE,
            organizer=self.user,
            status=Event.Status.PUBLISHED,
            visibility=Event.Visibility.PUBLIC,
            starts_at=timezone.now() + timedelta(days=1),
            summary="A local trail running event.",
        )

        response = self.client.get(
            reverse("events:event_detail", kwargs={"slug": event.slug})
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "application/ld+json")
        self.assertContains(response, '"@type": "SportsEvent"')
        self.assertContains(response, "Community Trail Run")

    def test_event_rsvp(self):
        event = Event.objects.create(
            title="Yoga Session",
            event_type=Event.EventType.WORKSHOP,
            organizer=self.user,
            status=Event.Status.PUBLISHED,
            starts_at=timezone.now() + timedelta(days=1),
        )
        response = self.client.post(
            reverse("events:event_rsvp", kwargs={"slug": event.slug}),
            {"status": "going"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            EventRegistration.objects.filter(
                event=event, user=self.user, status="going"
            ).exists()
        )

    def test_carpool_join_and_leave(self):
        driver = User.objects.create_user(username="driver", password="pw")
        event = Event.objects.create(
            title="Carpool Ride",
            event_type=Event.EventType.SOCIAL,
            organizer=self.user,
            status=Event.Status.PUBLISHED,
            starts_at=timezone.now() + timedelta(days=1),
        )
        offer = Event.objects.get(pk=event.pk)  # sanity
        from events.models import CarpoolOffer

        offer = CarpoolOffer.objects.create(
            event=event,
            driver=driver,
            leaves_at=timezone.now() + timedelta(days=1),
            seats_available=1,
        )
        response = self.client.post(
            reverse(
                "events:carpool_join",
                kwargs={"slug": event.slug, "offer_id": offer.pk},
            )
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            offer.passengers.filter(user=self.user).exists()
        )
        response = self.client.post(
            reverse(
                "events:carpool_leave",
                kwargs={"slug": event.slug, "offer_id": offer.pk},
            )
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(offer.passengers.filter(user=self.user).exists())

    def test_event_chat_requires_attendance(self):
        event = Event.objects.create(
            title="Secret Club",
            event_type=Event.EventType.SOCIAL,
            organizer=self.user,
            status=Event.Status.PUBLISHED,
            starts_at=timezone.now() + timedelta(days=1),
        )
        # organizer may always join
        response = self.client.get(reverse("events:event_chat", kwargs={"slug": event.slug}))
        self.assertEqual(response.status_code, 302)
        # a non-attendee is bounced back
        other = User.objects.create_user(username="lurker", password="pw")
        self.client.force_login(other)
        response = self.client.get(reverse("events:event_chat", kwargs={"slug": event.slug}))
        self.assertEqual(response.status_code, 302)
        self.assertIn(f"/events/{event.slug}/", response.url)
