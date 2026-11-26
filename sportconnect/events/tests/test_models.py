
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from datetime import timedelta

from events.models import (
    Event,
    EventRegistration,
    VolunteerShift,
    VolunteerSignup,
)

User = get_user_model()


class EventTests(TestCase):
    def setUp(self):
        self.organizer = User.objects.create_user(username="organizer1", password="pw")
        self.event = Event.objects.create(
            title="Comrades Marathon",
            event_type=Event.EventType.RACE,
            organizer=self.organizer,
            starts_at=timezone.now() + timedelta(days=30),
        )

    def test_slug_generated(self):
        self.assertEqual(self.event.slug, "comrades-marathon")

    def test_default_status_draft(self):
        self.assertEqual(self.event.status, "draft")

    def test_publish_sets_published_at(self):
        self.event.publish()
        self.assertEqual(self.event.status, "published")
        self.assertIsNotNone(self.event.published_at)

    def test_registration_unique_per_user(self):
        EventRegistration.objects.create(event=self.event, user=self.organizer)
        with self.assertRaises(Exception):
            EventRegistration.objects.create(event=self.event, user=self.organizer)

    def test_volunteer_signup_unique(self):
        shift = VolunteerShift.objects.create(
            event=self.event,
            title="Marshal",
            starts_at=timezone.now(),
            ends_at=timezone.now() + timedelta(hours=4),
            slots=10,
        )
        VolunteerSignup.objects.create(shift=shift, user=self.organizer)
        with self.assertRaises(Exception):
            VolunteerSignup.objects.create(shift=shift, user=self.organizer)
