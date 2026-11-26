from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from teams.models import Fixture, Season, Team, TeamMembership

User = get_user_model()


class TeamsTests(TestCase):
    def setUp(self):
        self.manager = User.objects.create_user(username="manager1", password="pw")
        self.team = Team.objects.create(name="Stormers U20", manager=self.manager)

    def test_slug_generated(self):
        self.assertEqual(self.team.slug, "stormers-u20")

    def test_membership_unique(self):
        player = User.objects.create_user(username="player1", password="pw")
        TeamMembership.objects.create(team=self.team, user=player, status="active")
        with self.assertRaises(Exception):
            TeamMembership.objects.create(team=self.team, user=player)

    def test_fixture_status_default(self):
        other = Team.objects.create(name="Bulls U20")
        fixture = Fixture.objects.create(home_team=self.team, away_team=other, starts_at=timezone.now())
        self.assertEqual(fixture.status, "scheduled")

    def test_season_unique_per_team(self):
        Season.objects.create(team=self.team, name="2026")
        with self.assertRaises(Exception):
            Season.objects.create(team=self.team, name="2026")
