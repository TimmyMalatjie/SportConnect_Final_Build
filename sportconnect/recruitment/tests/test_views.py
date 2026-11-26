from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from recruitment.models import RecruitmentApplication, RecruitmentPost
from teams.models import Team

User = get_user_model()


class RecruitmentPostCrudViewTests(TestCase):
    def setUp(self):
        self.manager = User.objects.create_user(username="manager", password="pw")
        self.applicant = User.objects.create_user(username="applicant", password="pw")
        self.other_user = User.objects.create_user(username="other", password="pw")
        self.team = Team.objects.create(
            name="Harbour Runners",
            manager=self.manager,
            visibility="public",
        )
        self.post = RecruitmentPost.objects.create(
            team=self.team,
            posted_by=self.manager,
            title="Looking for a distance runner",
            post_kind=RecruitmentPost.PostKind.PLAYER_WANTED,
            status=RecruitmentPost.Status.ACTIVE,
            visibility="public",
            description="Join the team for the new season.",
        )

    def _post_data(self, **overrides):
        data = {
            "title": "New recruitment opportunity",
            "post_kind": RecruitmentPost.PostKind.TRYOUT,
            "description": "Come try out.",
            "requirements": "",
            "positions": "",
            "age_min": "",
            "age_max": "",
            "deadline_on": "",
            "trial_on": "",
            "trial_venue": "",
            "team": self.team.pk,
            "visibility": "public",
            "status": RecruitmentPost.Status.ACTIVE,
        }
        data.update(overrides)
        return data

    def test_recruitment_list_uses_slug_and_team_name(self):
        self.client.force_login(self.other_user)
        response = self.client.get(reverse("recruitment:recruitmentpost_list"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.post.title)
        self.assertContains(response, self.team.name)
        self.assertContains(
            response,
            f'href="{reverse("recruitment:recruitmentpost_detail", kwargs={"slug": self.post.slug})}"',
        )

    def test_manager_can_create_post_for_managed_team(self):
        self.client.force_login(self.manager)
        response = self.client.post(
            reverse("recruitment:recruitmentpost_create"),
            self._post_data(),
        )

        post = RecruitmentPost.objects.get(slug="new-recruitment-opportunity")
        self.assertRedirects(
            response,
            reverse(
                "recruitment:recruitmentpost_detail",
                kwargs={"slug": post.slug},
            ),
        )
        self.assertEqual(post.posted_by, self.manager)
        self.assertEqual(post.status, RecruitmentPost.Status.ACTIVE)

    def test_manager_cannot_create_post_for_another_users_team(self):
        other_team = Team.objects.create(name="City Cyclists", manager=self.other_user)
        self.client.force_login(self.manager)

        response = self.client.post(
            reverse("recruitment:recruitmentpost_create"),
            self._post_data(team=other_team.pk),
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(
            RecruitmentPost.objects.filter(title="New recruitment opportunity").exists()
        )

    def test_manager_can_update_post(self):
        self.client.force_login(self.manager)
        response = self.client.post(
            reverse(
                "recruitment:recruitmentpost_update",
                kwargs={"slug": self.post.slug},
            ),
            self._post_data(
                title="Updated recruitment post",
                status=RecruitmentPost.Status.FILLED,
            ),
        )

        self.assertRedirects(
            response,
            reverse(
                "recruitment:recruitmentpost_detail",
                kwargs={"slug": self.post.slug},
            ),
        )
        self.post.refresh_from_db()
        self.assertEqual(self.post.title, "Updated recruitment post")
        self.assertEqual(self.post.status, RecruitmentPost.Status.FILLED)

    def test_non_manager_cannot_update_or_delete_post(self):
        self.client.force_login(self.other_user)
        update_response = self.client.get(
            reverse(
                "recruitment:recruitmentpost_update",
                kwargs={"slug": self.post.slug},
            )
        )
        delete_response = self.client.get(
            reverse(
                "recruitment:recruitmentpost_delete",
                kwargs={"slug": self.post.slug},
            )
        )

        self.assertEqual(update_response.status_code, 403)
        self.assertEqual(delete_response.status_code, 403)
        self.assertTrue(RecruitmentPost.objects.filter(pk=self.post.pk).exists())

    def test_manager_can_delete_post_with_post(self):
        self.client.force_login(self.manager)
        delete_url = reverse(
            "recruitment:recruitmentpost_delete",
            kwargs={"slug": self.post.slug},
        )

        self.assertEqual(self.client.get(delete_url).status_code, 200)
        response = self.client.post(delete_url)

        self.assertRedirects(response, reverse("recruitment:recruitmentpost_list"))
        self.assertFalse(RecruitmentPost.objects.filter(pk=self.post.pk).exists())

    def test_applicant_can_submit_once_using_post(self):
        self.client.force_login(self.applicant)
        apply_url = reverse(
            "recruitment:recruitmentpost_apply",
            kwargs={"slug": self.post.slug},
        )

        self.assertEqual(self.client.get(apply_url).status_code, 405)
        response = self.client.post(
            apply_url,
            {"message": "I am interested.", "position": "Runner"},
        )

        self.assertRedirects(
            response,
            reverse(
                "recruitment:recruitmentpost_detail",
                kwargs={"slug": self.post.slug},
            ),
        )
        self.assertEqual(
            RecruitmentApplication.objects.filter(
                post=self.post, applicant=self.applicant
            ).count(),
            1,
        )


class ApplicationTrackingViewTests(TestCase):
    def setUp(self):
        self.manager = User.objects.create_user(username="track_manager", password="pw")
        self.applicant = User.objects.create_user(username="track_applicant", password="pw")
        self.stranger = User.objects.create_user(username="track_stranger", password="pw")
        self.team = Team.objects.create(
            name="Track Team", manager=self.manager, visibility="public"
        )
        self.post = RecruitmentPost.objects.create(
            team=self.team,
            posted_by=self.manager,
            title="Track trial",
            post_kind=RecruitmentPost.PostKind.TRYOUT,
            status=RecruitmentPost.Status.ACTIVE,
            visibility="public",
        )
        self.application = RecruitmentApplication.objects.create(
            post=self.post, applicant=self.applicant, message="I can run."
        )

    def test_applicant_can_view_own_application_detail(self):
        self.client.force_login(self.applicant)
        response = self.client.get(
            reverse(
                "recruitment:recruitmentapplication_detail",
                kwargs={"pk": self.application.pk},
            )
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "I can run.")

    def test_manager_can_view_applicant_detail(self):
        self.client.force_login(self.manager)
        response = self.client.get(
            reverse(
                "recruitment:recruitmentapplication_detail",
                kwargs={"pk": self.application.pk},
            )
        )
        self.assertEqual(response.status_code, 200)

    def test_stranger_cannot_view_application(self):
        self.client.force_login(self.stranger)
        self.assertEqual(
            self.client.get(
                reverse(
                    "recruitment:recruitmentapplication_detail",
                    kwargs={"pk": self.application.pk},
                )
            ).status_code,
            403,
        )

    def test_scorecard_renders_criteria_inputs(self):
        from recruitment.models import EvaluationCriterion, EvaluationForm

        form = EvaluationForm.objects.create(post=self.post, name="Tryout sheet")
        EvaluationCriterion.objects.create(
            form=form, name="Speed", weight=2, position=0
        )
        EvaluationCriterion.objects.create(
            form=form, name="Endurance", weight=1, position=1
        )
        self.client.force_login(self.manager)
        response = self.client.get(
            reverse(
                "recruitment:evaluation_scorecard",
                kwargs={"pk": self.application.pk},
            )
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Tryout sheet")
        self.assertContains(response, "Speed")
        self.assertContains(response, "Endurance")

    def test_scorecard_submission_records_weighted_result(self):
        from recruitment.models import EvaluationCriterion, EvaluationForm, EvaluationResult

        form = EvaluationForm.objects.create(post=self.post, name="Tryout sheet")
        speed = EvaluationCriterion.objects.create(
            form=form, name="Speed", weight=2, position=0
        )
        EvaluationCriterion.objects.create(
            form=form, name="Endurance", weight=1, position=1
        )
        self.client.force_login(self.manager)
        response = self.client.post(
            reverse(
                "recruitment:evaluation_scorecard",
                kwargs={"pk": self.application.pk},
            ),
            {
                "form": form.pk,
                f"score_{speed.pk}": "8",
                "outcome": "offer",
                "notes": "Strong finish",
            },
        )
        self.assertRedirects(
            response,
            reverse(
                "recruitment:recruitmentapplication_detail",
                kwargs={"pk": self.application.pk},
            ),
        )
        result = EvaluationResult.objects.get(application=self.application)
        self.assertEqual(result.scores["Speed"], 8.0)
        self.assertEqual(result.outcome, "offer")
