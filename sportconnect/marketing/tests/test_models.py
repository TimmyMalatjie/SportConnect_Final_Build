from django.contrib.auth import get_user_model
from django.test import TestCase

from marketing.models import AdPlacement, Referral, Sponsor
from marketing.services import attribute_referral, generate_referral_code, record_ad_click, record_ad_impression

User = get_user_model()


class MarketingTests(TestCase):
    def setUp(self):
        self.referrer = User.objects.create_user(username="referrer", password="pw")
        self.referee = User.objects.create_user(username="referee", password="pw")
        self.sponsor = Sponsor.objects.create(name="Acme")

    def test_generate_and_attribute_referral(self):
        ref = generate_referral_code(self.referrer)
        self.assertTrue(ref.referral_code)
        attributed = attribute_referral(ref.referral_code, self.referee)
        self.assertIsNotNone(attributed)
        self.assertEqual(attributed.referee, self.referee)

    def test_ad_tracking(self):
        placement = AdPlacement.objects.create(sponsor=self.sponsor, kind=AdPlacement.Kind.BANNER, title="Ad")
        record_ad_impression(placement)
        placement.refresh_from_db()
        self.assertEqual(placement.impression_count, 1)
        record_ad_click(placement)
        placement.refresh_from_db()
        self.assertEqual(placement.click_count, 1)
