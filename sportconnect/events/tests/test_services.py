from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from events.exceptions import CarpoolFullError
from events.models import CarpoolOffer, CarpoolPassenger, Event, EventRegistration
from events.services import (
    cancel_carpool_offer,
    create_carpool_offer,
    join_carpool_offer,
    leave_carpool_offer,
    set_registration_status,
)
from messaging.models import Conversation, ConversationParticipant
from messaging.services import get_or_create_event_conversation

User = get_user_model()


class CarpoolServiceTests(TestCase):
    def setUp(self):
        self.driver = User.objects.create_user(username="driver", password="pw")
        self.rider = User.objects.create_user(username="rider", password="pw")
        self.organizer = User.objects.create_user(username="organizer", password="pw")
        self.event = Event.objects.create(
            title="Saturday Ride",
            event_type=Event.EventType.SOCIAL,
            organizer=self.organizer,
            starts_at=timezone.now() + timedelta(days=7),
        )
        self.offer = create_carpool_offer(
            self.driver,
            self.event,
            leaves_at=timezone.now() + timedelta(days=7, hours=-1),
            seats_available=2,
        )

    def test_join_carpool_offer_creates_passenger(self):
        passenger = join_carpool_offer(self.rider, self.offer)
        self.assertEqual(passenger.user, self.rider)
        self.assertTrue(CarpoolPassenger.objects.filter(offer=self.offer, user=self.rider).exists())

    def test_join_carpool_offer_full_raises(self):
        other = User.objects.create_user(username="other", password="pw")
        join_carpool_offer(self.rider, self.offer)
        join_carpool_offer(other, self.offer)
        third = User.objects.create_user(username="third", password="pw")
        with self.assertRaises(CarpoolFullError):
            join_carpool_offer(third, self.offer)

    def test_leave_carpool_offer_removes_passenger(self):
        join_carpool_offer(self.rider, self.offer)
        leave_carpool_offer(self.rider, self.offer)
        self.assertFalse(CarpoolPassenger.objects.filter(offer=self.offer, user=self.rider).exists())

    def test_cancel_carpool_offer_deletes_offer(self):
        cancel_carpool_offer(self.offer)
        self.assertFalse(CarpoolOffer.objects.filter(pk=self.offer.pk).exists())


class EventChatTests(TestCase):
    def setUp(self):
        self.organizer = User.objects.create_user(username="organizer", password="pw")
        self.attendee = User.objects.create_user(username="attendee", password="pw")
        self.outsider = User.objects.create_user(username="outsider", password="pw")
        self.event = Event.objects.create(
            title="Trail Run",
            event_type=Event.EventType.SOCIAL,
            organizer=self.organizer,
            starts_at=timezone.now() + timedelta(days=7),
        )

    def test_going_attendee_gets_conversation(self):
        EventRegistration.objects.create(
            event=self.event, user=self.attendee, status=EventRegistration.Status.GOING
        )
        conversation = get_or_create_event_conversation(self.event, self.attendee)
        self.assertEqual(conversation.event, self.event)
        self.assertEqual(conversation.kind, Conversation.Kind.GROUP)
        self.assertTrue(
            ConversationParticipant.objects.filter(
                conversation=conversation, user=self.attendee
            ).exists()
        )

    def test_outsider_denied(self):
        with self.assertRaises(PermissionError):
            get_or_create_event_conversation(self.event, self.outsider)

    def test_organizer_can_join_without_registration(self):
        conversation = get_or_create_event_conversation(self.event, self.organizer)
        self.assertEqual(conversation.event, self.event)

    def test_same_conversation_returned(self):
        EventRegistration.objects.create(
            event=self.event, user=self.attendee, status=EventRegistration.Status.GOING
        )
        first = get_or_create_event_conversation(self.event, self.organizer)
        second = get_or_create_event_conversation(self.event, self.attendee)
        self.assertEqual(first.pk, second.pk)


class RegistrationStatusTests(TestCase):
    def test_set_registration_status(self):
        organizer = User.objects.create_user(username="org", password="pw")
        attendee = User.objects.create_user(username="att", password="pw")
        event = Event.objects.create(
            title="Yoga",
            event_type=Event.EventType.WORKSHOP,
            organizer=organizer,
            starts_at=timezone.now() + timedelta(days=1),
        )
        registration = EventRegistration.objects.create(event=event, user=attendee)
        set_registration_status(registration, EventRegistration.Status.ATTENDED)
        registration.refresh_from_db()
        self.assertEqual(registration.status, EventRegistration.Status.ATTENDED)
