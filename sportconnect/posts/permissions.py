"""Posts permissions module - access control for social posting."""

from core.permissions import StaffOrOwnerMixin, is_staff_or_owner
from posts.models import Post, Comment, Reaction, Mention, EncouragementMessage


def can_view_post(user: object, post: Post) -> bool:
    """Check if user can view a post."""
    if not user or not user.is_authenticated:
        return False
    if user.is_staff:
        return True
    if post.status != "published":
        return is_staff_or_owner(user, post, "profile__user")
    return True


def can_create_post(user: object) -> bool:
    """Check if user can create a post."""
    if not user or not user.is_authenticated:
        return False
    return True


def can_edit_post(user: object, post: Post) -> bool:
    """Check if user can edit a post."""
    return is_staff_or_owner(user, post, "profile__user")


def can_delete_post(user: object, post: Post) -> bool:
    """Check if user can delete a post."""
    return can_edit_post(user, post)


def can_view_comment(user: object, comment: Comment) -> bool:
    """Check if user can view a comment."""
    if not user or not user.is_authenticated:
        return False
    if is_staff_or_owner(user, comment, "author"):
        return True
    target = comment.target
    visible_to = getattr(getattr(target, "objects", None), "visible_to", None)
    if callable(visible_to):
        return visible_to(user).filter(pk=target.pk).exists()
    return True


def can_edit_comment(user: object, comment: Comment) -> bool:
    """Check if user can edit a comment."""
    return is_staff_or_owner(user, comment, "author")


def can_delete_comment(user: object, comment: Comment) -> bool:
    """Check if user can delete a comment."""
    return can_edit_comment(user, comment)


class PostOwnerRequiredMixin(StaffOrOwnerMixin):
    """Mixin to ensure only post owner or staff can manage."""

    owner_fields = ("profile__user",)
    permission_denied_message = "You do not have permission to manage this post"


class CommentOwnerRequiredMixin(StaffOrOwnerMixin):
    """Mixin to ensure only comment owner or staff can manage."""

    owner_fields = ("author",)
    permission_denied_message = "You do not have permission to manage this comment"
