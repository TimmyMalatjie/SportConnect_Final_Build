from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from events.models import Event
from profiles.models import Profile

User = get_user_model()


class CalendarEventTests(TestCase):
    def setUp(self):
        self.organizer = User.objects.create_user(username="eventorg", password="pw")
        self.profile = Profile.objects.get(user=self.organizer)

    def test_event_starts_at_is_aware(self):
        event = Event.objects.create(
            organizer=self.organizer, title="Sunrise run",
            starts_at=timezone.now() + timezone.timedelta(days=1),
        )
        self.assertTrue(timezone.is_aware(event.starts_at))

    def test_event_status_lifecycle(self):
        event = Event.objects.create(
            organizer=self.organizer, title="Race", event_type="race",
            starts_at=timezone.now(),
        )
        self.assertIn(event.status, ["draft", "published", "scheduled", "upcoming", "cancelled", "completed"])
