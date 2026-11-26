"""Jobs permissions module."""
from django.core.exceptions import PermissionDenied
from django.contrib.auth.mixins import UserPassesTestMixin
from jobs.models import JobApplication


def can_manage_job_application(user: object, application: JobApplication) -> bool:
    """Check if user can manage job application."""
    if not user or not user.is_authenticated:
        return False
    if user.is_staff:
        return True
    if not hasattr(user, "profile"):
        return False
    return user.profile == application.profile


class JobApplicationOwnerRequiredMixin(UserPassesTestMixin):
    def test_func(self) -> bool:
        application = self.get_object()
        user = self.request.user
        if user.is_staff:
            return True
        if not hasattr(user, "profile"):
            return False
        return user.profile == application.profile
    def handle_no_permission(self):
        raise PermissionDenied("You do not own this application")
