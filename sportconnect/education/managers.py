from django.db import models
from core.managers import VisibilityManager, VisibilityQuerySet


class ArticleQuerySet(VisibilityQuerySet):
    owner_field = "author"

    def published(self):
        return self.filter(status=self.model.Status.PUBLISHED)


class ArticleManager(models.Manager.from_queryset(ArticleQuerySet)):
    pass

class CollectionQuerySet(VisibilityQuerySet):
    owner_field = "owner"


class CollectionManager(models.Manager.from_queryset(CollectionQuerySet)):
    pass

class LearningPathQuerySet(VisibilityQuerySet):
    owner_field = "owner"


class LearningPathManager(models.Manager.from_queryset(LearningPathQuerySet)):
    pass

class QuizQuerySet(VisibilityQuerySet):
    owner_field = "owner"


class QuizManager(models.Manager.from_queryset(QuizQuerySet)):
    pass
