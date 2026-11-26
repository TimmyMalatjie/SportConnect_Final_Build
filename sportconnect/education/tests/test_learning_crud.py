from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from education.models import LearningPath, LearningPathStep, Quiz, QuizChoice, QuizQuestion

User = get_user_model()


class LearningPathCrudTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="pathowner", password="pw")
        self.other = User.objects.create_user(username="other", password="pw")
        self.path = LearningPath.objects.create(
            title="Beginner Running", owner=self.owner
        )

    def test_owner_can_create_path(self):
        self.client.force_login(self.owner)
        response = self.client.post(
            reverse("education:learningpath_create"),
            {
                "title": "Advanced Trail",
                "description": "",
                "estimated_hours": "10",
                "skill_level": "advanced",
                "visibility": "public",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            LearningPath.objects.filter(title="Advanced Trail", owner=self.owner).exists()
        )

    def test_owner_can_add_and_delete_step(self):
        self.client.force_login(self.owner)
        response = self.client.post(
            reverse(
                "education:learningpathstep_create",
                kwargs={"slug": self.path.slug},
            ),
            {"position": "1", "title": "Warm up", "description": "", "article": "", "video": ""},
        )
        self.assertEqual(response.status_code, 302)
        step = self.path.steps.get()
        response = self.client.post(
            reverse(
                "education:learningpathstep_delete",
                kwargs={"slug": self.path.slug, "step_id": step.pk},
            )
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(self.path.steps.exists())

    def test_other_user_cannot_edit_path(self):
        self.client.force_login(self.other)
        response = self.client.post(
            reverse(
                "education:learningpath_update",
                kwargs={"slug": self.path.slug},
            ),
            {"title": "Hijacked", "estimated_hours": "1", "skill_level": "beginner", "visibility": "public"},
        )
        self.assertEqual(response.status_code, 404)
        self.path.refresh_from_db()
        self.assertEqual(self.path.title, "Beginner Running")


class QuizCrudTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="quizowner", password="pw")
        self.other = User.objects.create_user(username="quizother", password="pw")
        self.quiz = Quiz.objects.create(title="Rules Quiz", owner=self.owner)
        self.question = QuizQuestion.objects.create(
            quiz=self.quiz, prompt="What is a try?", position=1
        )
        self.choice = QuizChoice.objects.create(
            question=self.question, text="Five points", is_correct=True, position=1
        )

    def _quiz_url(self, name, **kwargs):
        kwargs.setdefault("slug", self.quiz.slug)
        return reverse(f"education:{name}", kwargs=kwargs)

    def test_owner_can_manage_question_and_choice(self):
        self.client.force_login(self.owner)
        response = self.client.post(
            self._quiz_url("quizquestion_create"),
            {"prompt": "Second question?", "position": "2"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.quiz.questions.count(), 2)

        response = self.client.post(
            self._quiz_url(
                "quizchoice_delete",
                question_id=self.question.pk,
                choice_id=self.choice.pk,
            )
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(QuizChoice.objects.filter(pk=self.choice.pk).exists())

    def test_owner_can_delete_quiz(self):
        self.client.force_login(self.owner)
        response = self.client.post(self._quiz_url("quiz_delete"))
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Quiz.objects.filter(pk=self.quiz.pk).exists())

    def test_other_user_cannot_delete_quiz(self):
        self.client.force_login(self.other)
        response = self.client.post(self._quiz_url("quiz_delete"))
        self.assertEqual(response.status_code, 404)
        self.assertTrue(Quiz.objects.filter(pk=self.quiz.pk).exists())
