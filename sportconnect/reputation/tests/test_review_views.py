from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from reputation.models import Review, ReviewResponse

User = get_user_model()


class ReviewViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.reviewer = User.objects.create_user("reviewer", password="pw-test")
        cls.reviewee = User.objects.create_user("reviewee", password="pw-test")
        cls.other = User.objects.create_user("other-reviewer", password="pw-test")
        cls.review = Review.objects.create(
            reviewer=cls.reviewer,
            reviewee=cls.reviewee,
            rating=5,
            title="Excellent coach",
            body="Clear communication and useful sessions.",
        )

    def test_public_review_list_and_detail_render(self):
        self.client.force_login(self.other)

        list_response = self.client.get(reverse("reputation:review_list"))
        detail_response = self.client.get(
            reverse("reputation:review_detail", kwargs={"pk": self.review.pk})
        )

        self.assertEqual(list_response.status_code, 200)
        self.assertContains(list_response, "Excellent coach")
        self.assertEqual(detail_response.status_code, 200)
        self.assertContains(detail_response, "Clear communication")

    def test_create_assigns_reviewer_and_prevents_self_review(self):
        self.client.force_login(self.reviewer)
        form_response = self.client.get(reverse("reputation:review_create"))
        self.assertNotContains(form_response, f'value="{self.reviewer.pk}"')

        response = self.client.post(
            reverse("reputation:review_create"),
            {
                "reviewee": self.other.pk,
                "rating": 4,
                "title": "Good teammate",
                "body": "Reliable and encouraging.",
            },
        )

        created = Review.objects.get(reviewee=self.other)
        self.assertEqual(created.reviewer, self.reviewer)
        self.assertRedirects(
            response,
            reverse("reputation:review_detail", kwargs={"pk": created.pk}),
        )

    def test_owner_can_update_and_delete_review(self):
        self.client.force_login(self.reviewer)
        update_url = reverse(
            "reputation:review_update", kwargs={"pk": self.review.pk}
        )

        response = self.client.post(
            update_url,
            {"rating": 3, "title": "Updated", "body": "Updated feedback."},
        )

        self.assertRedirects(
            response,
            reverse("reputation:review_detail", kwargs={"pk": self.review.pk}),
        )
        self.review.refresh_from_db()
        self.assertEqual(self.review.rating, 3)
        self.assertEqual(self.review.title, "Updated")

        delete_url = reverse(
            "reputation:review_delete", kwargs={"pk": self.review.pk}
        )
        self.assertEqual(self.client.get(delete_url).status_code, 200)
        self.client.post(delete_url)
        self.assertFalse(Review.objects.filter(pk=self.review.pk).exists())

    def test_other_user_cannot_update_or_delete_review(self):
        self.client.force_login(self.other)

        self.assertEqual(
            self.client.get(
                reverse("reputation:review_update", kwargs={"pk": self.review.pk})
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(
                reverse("reputation:review_delete", kwargs={"pk": self.review.pk})
            ).status_code,
            404,
        )

    def test_reviewee_can_create_and_update_response(self):
        self.client.force_login(self.reviewee)
        respond_url = reverse(
            "reputation:review_respond", kwargs={"pk": self.review.pk}
        )

        response = self.client.post(respond_url, {"body": "Thank you for sharing."})

        self.assertRedirects(
            response,
            reverse("reputation:review_detail", kwargs={"pk": self.review.pk}),
        )
        saved = ReviewResponse.objects.get(review=self.review)
        self.assertEqual(saved.author, self.reviewee)
        self.assertEqual(saved.body, "Thank you for sharing.")

        self.client.post(respond_url, {"body": "Updated reply."})
        saved.refresh_from_db()
        self.assertEqual(saved.body, "Updated reply.")

    def test_unpublished_review_is_visible_only_to_participants(self):
        self.review.is_published = False
        self.review.save(update_fields=["is_published", "updated_at"])

        self.client.force_login(self.other)
        self.assertEqual(
            self.client.get(
                reverse("reputation:review_detail", kwargs={"pk": self.review.pk})
            ).status_code,
            404,
        )

        self.client.force_login(self.reviewer)
        self.assertEqual(
            self.client.get(
                reverse("reputation:review_detail", kwargs={"pk": self.review.pk})
            ).status_code,
            200,
        )
