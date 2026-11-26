from django.db import models

from core.managers import VisibilityQuerySet, visible_to_user
from core.models import SoftDeleteQuerySet


class PostQuerySet(SoftDeleteQuerySet):
    owner_field = "author"

    def visible_to(self, user):
        queryset = visible_to_user(self, user, self.owner_field)
        if user is not None and user.is_authenticated:
            from connections.services import muted_keywords_for_user

            for keyword in muted_keywords_for_user(user):
                queryset = (
                    queryset.exclude(body__icontains=keyword)
                    .exclude(topic__icontains=keyword)
                    .exclude(hashtags__name__icontains=keyword)
                )
        return queryset

    def published(self):
        return self.filter(status=self.model.Status.PUBLISHED)


class PostManager(models.Manager.from_queryset(PostQuerySet)):
    def get_queryset(self):
        return super().get_queryset().filter(deleted_at__isnull=True)


class CommentQuerySet(VisibilityQuerySet):
    owner_field = "author"


class CommentManager(models.Manager.from_queryset(CommentQuerySet)):
    pass
