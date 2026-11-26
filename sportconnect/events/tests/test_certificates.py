from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from events.models import Event, ResultCertificate

User = get_user_model()


class MyCertificatesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("runner", password="pw-12345")
        cls.other = User.objects.create_user("other", password="pw-12345")

    def setUp(self):
        now = timezone.now()
        self.event = Event.objects.create(
            organizer=self.user,
            title="City Marathon",
            starts_at=now + timedelta(days=7),
            ends_at=now + timedelta(days=7, hours=4),
        )
        self.cert = ResultCertificate.objects.create(
            event=self.event,
            user=self.user,
            certificate_number="CERT-001",
        )

    def test_lists_own_certificates_only(self):
        ResultCertificate.objects.create(
            event=self.event, user=self.other, certificate_number="CERT-002"
        )
        self.client.force_login(self.user)
        response = self.client.get(reverse("events:my_certificates"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "CERT-001")
        self.assertNotContains(response, "CERT-002")
