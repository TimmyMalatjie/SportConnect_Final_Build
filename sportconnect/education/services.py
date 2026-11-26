from decimal import Decimal

from django.contrib.contenttypes.models import ContentType
from django.utils import timezone

from .models import Article, Collection, CollectionItem, Quiz, QuizAttempt


def can_edit_article(user, article):
    return user.is_authenticated and (user.is_staff or article.author_id == user.pk)


def delete_article(article):
    article.delete()
    return True


def create_collection(owner, name, description="", visibility="private"):
    return Collection.objects.create(owner=owner, name=name, description=description, visibility=visibility)


def add_collection_item(collection, target, position=0):
    ct = ContentType.objects.get_for_model(target)
    item, _ = CollectionItem.objects.get_or_create(
        collection=collection,
        content_type=ct,
        object_id=target.pk,
        defaults={"position": position},
    )
    return item


def remove_collection_item(collection, item_id):
    CollectionItem.objects.filter(collection=collection, pk=item_id).delete()


def score_quiz_attempt(quiz, user, submitted_answers):
    """submitted_answers: {question_id(str/int): choice_id or [choice_ids]}"""
    questions = list(quiz.questions.prefetch_related("choices").all())
    total = len(questions) or 1
    correct = 0
    normalized = {}
    for q in questions:
        key = str(q.pk)
        raw = submitted_answers.get(key) or submitted_answers.get(q.pk) or []
        if isinstance(raw, (str, int)):
            selected = [int(raw)]
        elif isinstance(raw, list):
            selected = [int(x) for x in raw if str(x).isdigit()]
        else:
            selected = []
        normalized[key] = selected
        correct_ids = set(q.choices.filter(is_correct=True).values_list("id", flat=True))
        if set(selected) == correct_ids and correct_ids:
            correct += 1
    score = (Decimal(correct) / Decimal(total)) * Decimal("100")
    passed = score >= (quiz.passing_score or Decimal("0"))
    attempt = QuizAttempt.objects.create(
        quiz=quiz,
        user=user,
        score=score.quantize(Decimal("0.01")),
        passed=passed,
        answers=normalized,
        completed_at=timezone.now(),
    )
    return attempt


def enroll_in_path(user, path):
    """Enroll a user in a learning path (idempotent)."""
    from .models import LearningPathEnrollment

    enrollment, _ = LearningPathEnrollment.objects.get_or_create(
        path=path, user=user
    )
    return enrollment


def unenroll_from_path(user, path):
    from .models import LearningPathEnrollment

    LearningPathEnrollment.objects.filter(path=path, user=user).delete()


def toggle_path_step(enrollment, step):
    """Mark a step complete/incomplete; stamps completed_at when all done."""
    if enrollment.completed_steps.filter(pk=step.pk).exists():
        enrollment.completed_steps.remove(step)
    else:
        enrollment.completed_steps.add(step)
    total = enrollment.path.steps.count()
    done = enrollment.completed_steps.count()
    if total and done >= total:
        enrollment.completed_at = enrollment.completed_at or timezone.now()
    else:
        enrollment.completed_at = None
    enrollment.save(update_fields=["completed_at", "updated_at"])
    return enrollment
