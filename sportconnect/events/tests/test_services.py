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


class CapacityAndWaitlistTests(TestCase):
    def setUp(self):
        self.organizer = User.objects.create_user(username="orgcap", password="pw")
        self.event = Event.objects.create(
            title="Fun Run",
            event_type=Event.EventType.RACE,
            organizer=self.organizer,
            starts_at=timezone.now() + timedelta(days=7),
            capacity=1,
        )

    def _user(self, name):
        return User.objects.create_user(username=name, password="pw")

    def test_rsvp_over_capacity_goes_to_waitlist(self):
        from events.services import rsvp

        first = self._user("first")
        second = self._user("second")
        rsvp(first, self.event)
        reg = rsvp(second, self.event)
        self.assertEqual(reg.status, EventRegistration.Status.WAITLISTED)

    def test_cancel_promotes_earliest_waitlisted(self):
        from events.services import cancel_registration, rsvp

        first = self._user("first2")
        second = self._user("second2")
        third = self._user("third2")
        r1 = rsvp(first, self.event)
        r2 = rsvp(second, self.event)
        r3 = rsvp(third, self.event)
        cancel_registration(r1)
        r2.refresh_from_db()
        r3.refresh_from_db()
        self.assertEqual(r2.status, EventRegistration.Status.GOING)
        self.assertEqual(r3.status, EventRegistration.Status.WAITLISTED)

    def test_existing_going_user_not_demoted_on_re_rsvp(self):
        from events.services import rsvp

        first = self._user("first3")
        second = self._user("second3")
        r1 = rsvp(first, self.event)
        rsvp(second, self.event)  # waitlisted
        again = rsvp(first, self.event)
        self.assertEqual(again.status, EventRegistration.Status.GOING)

    def test_set_registration_status_frees_spot_and_promotes(self):
        from events.services import rsvp

        first = self._user("first4")
        second = self._user("second4")
        r1 = rsvp(first, self.event)
        r2 = rsvp(second, self.event)
        set_registration_status(r1, EventRegistration.Status.CANCELLED)
        r2.refresh_from_db()
        self.assertEqual(r2.status, EventRegistration.Status.GOING)

    def test_uncapped_event_never_waitlists(self):
        from events.services import rsvp

        self.event.capacity = None
        self.event.save(update_fields=["capacity"])
        for i in range(3):
            reg = rsvp(self._user(f"u{i}"), self.event)
            self.assertEqual(reg.status, EventRegistration.Status.GOING)
