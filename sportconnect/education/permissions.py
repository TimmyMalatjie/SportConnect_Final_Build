"""Education permissions module."""
from django.core.exceptions import PermissionDenied
from django.contrib.auth.mixins import UserPassesTestMixin
from education.models import Article, Collection


def can_edit_article(user: object, article: Article) -> bool:
    """Check if user can edit article."""
    if not user or not user.is_authenticated:
        return False
    return user.is_staff


def can_manage_collection(user: object, collection: Collection) -> bool:
    """Check if user can manage collection."""
    if not user or not user.is_authenticated:
        return False
    if user.is_staff:
        return True
    if not hasattr(user, "profile"):
        return False
    return user.profile == collection.profile


class ArticleEditorRequiredMixin(UserPassesTestMixin):
    def test_func(self) -> bool:
        return self.request.user.is_staff
    def handle_no_permission(self):
        raise PermissionDenied("Editor access required")


class CollectionOwnerRequiredMixin(UserPassesTestMixin):
    def test_func(self) -> bool:
        collection = self.get_object()
        user = self.request.user
        if user.is_staff:
            return True
        if not hasattr(user, "profile"):
            return False
        return user.profile == collection.profile
    def handle_no_permission(self):
        raise PermissionDenied("You do not own this collection")
