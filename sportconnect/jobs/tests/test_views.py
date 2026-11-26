from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from jobs.models import JobListing


User = get_user_model()


class JobListingCrudViewTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="job_owner", password="pw")
        self.other_user = User.objects.create_user(username="job_other", password="pw")
        self.listing = JobListing.objects.create(
            poster=self.owner,
            title="Assistant Coach",
            listing_type=JobListing.ListingType.JOB,
            status=JobListing.Status.ACTIVE,
            description="Support the team.",
            location_text="Cape Town",
            visibility="public",
        )

    def test_owner_can_edit_and_delete_listing_by_slug(self):
        self.client.force_login(self.owner)
        edit_url = reverse(
            "jobs:joblisting_update", kwargs={"slug": self.listing.slug}
        )

        edit_response = self.client.post(
            edit_url,
            {
                "title": "Senior Assistant Coach",
                "listing_type": JobListing.ListingType.JOB,
                "description": "Lead training.",
                "requirements": "",
                "location_text": "Cape Town",
                "salary_min_amount": "",
                "salary_max_amount": "",
                "application_email": "",
                "application_url": "",
                "closes_on": "",
                "visibility": "public",
                "status": JobListing.Status.ACTIVE,
            },
        )
        self.assertRedirects(
            edit_response,
            reverse("jobs:joblisting_detail", kwargs={"slug": self.listing.slug}),
        )
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.title, "Senior Assistant Coach")

        delete_url = reverse(
            "jobs:joblisting_delete", kwargs={"slug": self.listing.slug}
        )
        confirmation = self.client.get(delete_url)
        self.assertEqual(confirmation.status_code, 200)
        response = self.client.post(delete_url)
        self.assertRedirects(response, reverse("jobs:joblisting_list"))
        self.assertFalse(JobListing.objects.filter(pk=self.listing.pk).exists())

    def test_non_owner_cannot_manage_listing(self):
        self.client.force_login(self.other_user)
        edit_response = self.client.get(
            reverse("jobs:joblisting_update", kwargs={"slug": self.listing.slug})
        )
        delete_response = self.client.post(
            reverse("jobs:joblisting_delete", kwargs={"slug": self.listing.slug})
        )

        self.assertEqual(edit_response.status_code, 403)
        self.assertEqual(delete_response.status_code, 403)
        self.assertTrue(JobListing.objects.filter(pk=self.listing.pk).exists())

    def test_detail_handles_missing_employer_and_shows_owner_actions(self):
        self.client.force_login(self.owner)

        response = self.client.get(
            reverse("jobs:joblisting_detail", kwargs={"slug": self.listing.slug})
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Cape Town")
        self.assertContains(
            response,
            reverse("jobs:joblisting_update", kwargs={"slug": self.listing.slug}),
        )

    def test_job_list_search_and_type_filters_are_applied(self):
        other_listing = JobListing.objects.create(
            poster=self.owner,
            title="Club photographer",
            listing_type=JobListing.ListingType.GIG,
            status=JobListing.Status.ACTIVE,
            description="Photograph events.",
            visibility="public",
        )

        self.client.force_login(self.other_user)
        response = self.client.get(
            reverse("jobs:joblisting_list"),
            {"q": "Assistant Coach", "listing_type": JobListing.ListingType.JOB},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.listing.title)
        self.assertNotContains(response, other_listing.title)
