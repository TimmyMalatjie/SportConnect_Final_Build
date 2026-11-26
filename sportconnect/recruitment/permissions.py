"""Recruitment permissions module."""
from django.core.exceptions import PermissionDenied
from django.contrib.auth.mixins import UserPassesTestMixin
from recruitment.models import RecruitmentPost


def can_manage_recruitment_post(user: object, post: RecruitmentPost) -> bool:
    """Check if user can manage recruitment post."""
    if not user or not user.is_authenticated:
        return False
    return user.is_staff


class RecruitmentStaffRequiredMixin(UserPassesTestMixin):
    def test_func(self) -> bool:
        return self.request.user.is_staff
    def handle_no_permission(self):
        raise PermissionDenied("Staff access required")
