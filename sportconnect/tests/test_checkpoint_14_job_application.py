from django.contrib.auth import get_user_model
from django.test import TestCase

from jobs.models import ApplicationStatusEvent, JobApplication, JobListing

User = get_user_model()


class JobTrackingTests(TestCase):
    def setUp(self):
        self.poster = User.objects.create_user(username="employer1", password="pw")
        self.applicant = User.objects.create_user(username="candidate1", password="pw")
        self.listing = JobListing.objects.create(
            poster=self.poster, title="Head Coach", listing_type="job",
            description="Lead the squad", status="active",
        )
        self.application = JobApplication.objects.create(
            listing=self.listing, applicant=self.applicant,
        )

    def test_application_status_event_records_transition(self):
        event = ApplicationStatusEvent.objects.create(
            application=self.application, from_status="submitted",
            to_status="in_review", changed_by=self.poster,
        )
        self.assertEqual(event.to_status, "in_review")
        self.assertEqual(self.application.status_events.count(), 1)

    def test_application_unique_per_listing(self):
        with self.assertRaises(Exception):
            JobApplication.objects.create(listing=self.listing, applicant=self.applicant)

    def test_listing_slug_generated(self):
        self.assertEqual(self.listing.slug, "head-coach")
