from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from communities.models import Community
from communities.selectors import (
    get_hub_weather_snapshot,
    list_hub_route_safety_ratings,
    list_local_events,
)
from events.models import Event
from locations.models import (
    City,
    Province,
    Route,
    SafetyRating,
    Suburb,
    Venue,
    WeatherSnapshot,
)

User = get_user_model()


class HubSelectorTests(TestCase):
    def setUp(self):
        self.province = Province.objects.create(name="Gauteng")
        self.city = City.objects.create(name="Johannesburg", province=self.province)
        self.suburb = Suburb.objects.create(name="Soweto", city=self.city)
        self.venue = Venue.objects.create(
            name="Moroka Park", suburb=self.suburb, place_name="Moroka Park, Soweto"
        )
        self.organizer = User.objects.create_user(username="org", password="pw")

    def _event(self, title, venue, days=7, status=Event.Status.PUBLISHED):
        return Event.objects.create(
            title=title,
            event_type=Event.EventType.SOCIAL,
            organizer=self.organizer,
            venue=venue,
            status=status,
            starts_at=timezone.now() + timedelta(days=days),
        )

    def test_suburb_hub_sees_local_events(self):
        community = Community.objects.create(
            name="Soweto Runners",
            community_type=Community.CommunityType.HUB,
            suburb=self.suburb,
        )
        local = self._event("Parkrun", self.venue)
        other_suburb = Suburb.objects.create(name="Sandton", city=self.city)
        other_venue = Venue.objects.create(name="Sandton Gym", suburb=other_suburb)
        self._event("Far Event", other_venue)

        events = list(list_local_events(community))
        self.assertIn(local, events)
        self.assertEqual(len(events), 1)

    def test_venue_hub_only_sees_venue_events(self):
        community = Community.objects.create(
            name="Moroka Park Crew",
            community_type=Community.CommunityType.HUB,
            venue=self.venue,
        )
        self._event("At Venue", self.venue)
        other_venue = Venue.objects.create(
            name="Other Park", suburb=self.suburb
        )
        self._event("Same Suburb", other_venue)

        events = list(list_local_events(community))
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0].venue, self.venue)

    def test_province_hub_sees_all_local_events(self):
        community = Community.objects.create(
            name="Gauteng Athletes",
            community_type=Community.CommunityType.HUB,
            province=self.province,
        )
        self._event("Joburg Event", self.venue)
        other_city = City.objects.create(name="Pretoria", province=self.province)
        other_suburb = Suburb.objects.create(name="Hatfield", city=other_city)
        other_venue = Venue.objects.create(name="Hatfield Track", suburb=other_suburb)
        self._event("Tshwane Event", other_venue)

        self.assertEqual(len(list(list_local_events(community))), 2)

    def test_past_and_draft_events_excluded(self):
        community = Community.objects.create(
            name="Soweto Runners",
            community_type=Community.CommunityType.HUB,
            suburb=self.suburb,
        )
        self._event("Past", self.venue, days=-1)
        self._event("Draft", self.venue, status=Event.Status.DRAFT)
        self.assertEqual(len(list(list_local_events(community))), 0)

    def test_hub_weather_snapshot(self):
        community = Community.objects.create(
            name="Moroka Park Crew",
            community_type=Community.CommunityType.HUB,
            venue=self.venue,
        )
        snapshot = WeatherSnapshot.objects.create(
            venue=self.venue, temperature_c="22.5", condition="Sunny"
        )
        self.assertEqual(get_hub_weather_snapshot(community), snapshot)

    def test_hub_without_location_returns_empty(self):
        community = Community.objects.create(
            name="Global Runners",
            community_type=Community.CommunityType.HUB,
        )
        self.assertEqual(len(list(list_local_events(community))), 0)
        self.assertIsNone(get_hub_weather_snapshot(community))

    def test_hub_route_safety_ratings(self):
        community = Community.objects.create(
            name="Soweto Runners",
            community_type=Community.CommunityType.HUB,
            suburb=self.suburb,
        )
        route = Route.objects.create(
            name="Moroka Park Loop",
            owner=self.organizer,
            place_name="Moroka Park, Soweto",
        )
        from django.contrib.contenttypes.models import ContentType

        report = SafetyRating.objects.create(
            content_type=ContentType.objects.get_for_model(Route),
            object_id=route.pk,
            user=self.organizer,
            rating=4,
            comment="Well-lit and busy in the morning",
        )

        reports = list(list_hub_route_safety_ratings(community))

        self.assertIn(report, reports)
