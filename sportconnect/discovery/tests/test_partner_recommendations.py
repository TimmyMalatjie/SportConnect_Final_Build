from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from athletes.models import PerformanceMetric, PerformanceMetricType
from connections.models import Block
from discovery.models import Recommendation
from discovery.services import generate_partner_recommendations
from locations.models import City, Province, Suburb, Venue
from profiles.models import AthleteProfile
from taxonomy.models import Interest, Sport, UserInterest

User = get_user_model()


class PartnerRecommendationTests(TestCase):
    def setUp(self):
        self.sport, _ = Sport.objects.get_or_create(name="Partner Test Run")
        self.other_sport, _ = Sport.objects.get_or_create(
            name="Partner Test Cricket"
        )
        self.interest, _ = Interest.objects.get_or_create(
            name="Partner Test Trail"
        )

        self.me = User.objects.create_user(username="me", password="pw")
        AthleteProfile.objects.create(
            profile=self.me.profile, sport=self.sport
        )
        UserInterest.objects.create(user=self.me, interest=self.interest)

        province = Province.objects.create(name="Gauteng")
        city = City.objects.create(name="Johannesburg", province=province)
        self.suburb = Suburb.objects.create(name="Sandton", city=city)
        self.venue = Venue.objects.create(name="Sandton Track", suburb=self.suburb)
        self.me.profile.training_facilities.add(self.venue)

        self.metric_type = PerformanceMetricType.objects.create(
            name="5k time", unit="seconds"
        )
        PerformanceMetric.objects.create(
            profile=self.me.profile,
            metric_type=self.metric_type,
            recorded_on=timezone.localdate(),
            value=1500,
            unit="seconds",
        )

        self.match = User.objects.create_user(username="match", password="pw")
        AthleteProfile.objects.create(
            profile=self.match.profile, sport=self.sport
        )
        UserInterest.objects.create(user=self.match, interest=self.interest)
        self.match.profile.training_facilities.add(self.venue)
        PerformanceMetric.objects.create(
            profile=self.match.profile,
            metric_type=self.metric_type,
            recorded_on=timezone.localdate(),
            value=1600,
            unit="seconds",
        )

        self.stranger = User.objects.create_user(username="stranger", password="pw")
        AthleteProfile.objects.create(
            profile=self.stranger.profile, sport=self.other_sport
        )

        self.blocked = User.objects.create_user(username="blocked", password="pw")
        AthleteProfile.objects.create(
            profile=self.blocked.profile, sport=self.sport
        )
        Block.objects.create(blocker=self.me, blocked=self.blocked)

    def test_partner_recommendations_rank_and_exclude(self):
        recs = generate_partner_recommendations(self.me)
        targets = {r.object_id: r for r in recs}

        self.assertIn(self.match.profile.pk, targets)
        self.assertNotIn(self.stranger.profile.pk, targets)
        self.assertNotIn(self.blocked.profile.pk, targets)

        rec = targets[self.match.profile.pk]
        self.assertEqual(rec.kind, Recommendation.Kind.PARTNER)
        self.assertGreaterEqual(rec.score, 75)
        self.assertIn("Same sport", rec.reason)

    def test_blocked_user_excluded_both_directions(self):
        # The blocked user also must not receive the requester as a partner.
        generate_partner_recommendations(self.blocked)
        recs = Recommendation.objects.filter(
            user=self.blocked, kind=Recommendation.Kind.PARTNER
        )
        self.assertFalse(
            recs.filter(object_id=self.me.profile.pk).exists()
        )
