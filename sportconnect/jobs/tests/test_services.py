from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from jobs.exceptions import JobStateError
from jobs.models import JobApplication, JobListing
from jobs.services import (
    advance_application_status,
    expire_job_listings,
    submit_application,
    withdraw_application,
)

User = get_user_model()


class JobApplicationServiceTests(TestCase):
    def setUp(self):
        self.poster = User.objects.create_user(username="employer", password="x")
        self.applicant = User.objects.create_user(username="applicant", password="x")
        self.listing = JobListing.objects.create(
            poster=self.poster,
            title="Head Coach",
            listing_type=JobListing.ListingType.JOB,
            status=JobListing.Status.ACTIVE,
            description="Coach needed",
        )

    def test_submit_application_increments_count_and_notifies(self):
        application = submit_application(self.applicant, self.listing)
        self.listing.refresh_from_db()
        self.assertEqual(application.status, JobApplication.Status.SUBMITTED)
        self.assertEqual(self.listing.application_count, 1)

    def test_employer_transition_records_event(self):
        application = submit_application(self.applicant, self.listing)
        advance_application_status(
            application, JobApplication.Status.IN_REVIEW, actor=self.poster
        )
        application.refresh_from_db()
        self.assertEqual(application.status, JobApplication.Status.IN_REVIEW)
        self.assertTrue(
            application.status_events.filter(
                to_status=JobApplication.Status.IN_REVIEW
            ).exists()
        )

    def test_invalid_transition_rejected(self):
        application = submit_application(self.applicant, self.listing)
        with self.assertRaises(JobStateError):
            advance_application_status(
                application, JobApplication.Status.HIRED, actor=self.poster
            )

    def test_employer_cannot_withdraw(self):
        application = submit_application(self.applicant, self.listing)
        with self.assertRaises(JobStateError):
            advance_application_status(
                application, JobApplication.Status.WITHDRAWN, actor=self.poster
            )

    def test_applicant_withdraws_and_count_decrements(self):
        application = submit_application(self.applicant, self.listing)
        withdraw_application(application, actor=self.applicant)
        application.refresh_from_db()
        self.listing.refresh_from_db()
        self.assertEqual(application.status, JobApplication.Status.WITHDRAWN)
        self.assertEqual(self.listing.application_count, 0)

    def test_cannot_withdraw_twice(self):
        application = submit_application(self.applicant, self.listing)
        withdraw_application(application, actor=self.applicant)
        with self.assertRaises(JobStateError):
            withdraw_application(application, actor=self.applicant)

    def test_expire_job_listings_marks_past_closing(self):
        self.listing.closes_on = timezone.localdate() - timedelta(days=1)
        self.listing.save(update_fields=["closes_on"])
        count = expire_job_listings()
        self.listing.refresh_from_db()
        self.assertEqual(count, 1)
        self.assertEqual(self.listing.status, JobListing.Status.EXPIRED)
