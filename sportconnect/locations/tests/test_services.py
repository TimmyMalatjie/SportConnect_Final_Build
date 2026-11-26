from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from locations.models import (
    City,
    Province,
    Suburb,
    Venue,
    WeatherSnapshot,
)
from locations.services import send_safety_advisories
from notifications.models import Notification
from teams.models import Team, TeamMembership, TeamTrainingSession

User = get_user_model()


class SafetyAdvisoryTests(TestCase):
    def setUp(self):
        self.coach = User.objects.create_user(username="coach", password="pw")
        self.member = User.objects.create_user(username="member", password="pw")
        self.left_member = User.objects.create_user(
            username="lefty", password="pw"
        )
        self.team = Team.objects.create(
            name="Storm Riders", manager=self.coach, visibility="public"
        )
        TeamMembership.objects.create(
            team=self.team,
            user=self.member,
            status=TeamMembership.Status.ACTIVE,
            role=TeamMembership.Role.PLAYER,
        )
        TeamMembership.objects.create(
            team=self.team,
            user=self.left_member,
            status=TeamMembership.Status.LEFT,
            role=TeamMembership.Role.PLAYER,
        )

        province = Province.objects.create(name="Advisory Test Province")
        city = City.objects.create(
            name="Advisory Test City", province=province
        )
        suburb = Suburb.objects.create(
            name="Advisory Test Suburb", city=city
        )
        self.venue = Venue.objects.create(
            name="Advisory Test Venue", suburb=suburb
        )
        WeatherSnapshot.objects.create(
            venue=self.venue,
            temperature_c=8,
            condition="Thunderstorm with heavy rain",
        )
        self.session = TeamTrainingSession.objects.create(
            team=self.team,
            title="Morning ride",
            starts_at=timezone.now() + timedelta(hours=12),
            venue=self.venue,
            coach=self.coach,
        )

    def test_advisory_notifies_active_members_and_coach_only(self):
        sent = send_safety_advisories()
        self.assertEqual(sent, 2)

        notified = set(
            Notification.objects.filter(
                title__startswith="Safety advisory"
            ).values_list("recipient_id", flat=True)
        )
        self.assertEqual(notified, {self.member.pk, self.coach.pk})

    def test_advisory_dedupes_within_window(self):
        send_safety_advisories()
        self.assertEqual(send_safety_advisories(), 0)

    def test_no_advisory_for_calm_conditions(self):
        WeatherSnapshot.objects.filter(venue=self.venue).update(
            condition="Clear skies"
        )
        # Suburb has no safety ratings, so nothing should trigger.
        self.assertEqual(send_safety_advisories(), 0)
