"""Reputation permissions module."""
from django.core.exceptions import PermissionDenied
from django.contrib.auth.mixins import UserPassesTestMixin
from reputation.models import Review, ReviewResponse, Testimonial


def can_edit_review(user: object, review: Review) -> bool:
    """Check if user can edit review."""
    if not user or not user.is_authenticated:
        return False
    if user.is_staff:
        return True
    if not hasattr(user, "profile"):
        return False
    return user.profile == review.reviewer


def can_respond_to_review(user: object, review: Review) -> bool:
    """Check if user can respond to review."""
    if not user or not user.is_authenticated:
        return False
    if user.is_staff:
        return True
    if not hasattr(user, "profile"):
        return False
    return user.profile == review.reviewed_profile


def can_manage_testimonial(user: object, testimonial: Testimonial) -> bool:
    """Check if user can manage testimonial."""
    if not user or not user.is_authenticated:
        return False
    if user.is_staff:
        return True
    if not hasattr(user, "profile"):
        return False
    return user.profile == testimonial.profile


class ReviewEditorRequiredMixin(UserPassesTestMixin):
    def test_func(self) -> bool:
        review = self.get_object()
        user = self.request.user
        if user.is_staff:
            return True
        if not hasattr(user, "profile"):
            return False
        return user.profile == review.reviewer
    def handle_no_permission(self):
        raise PermissionDenied("You did not write this review")
