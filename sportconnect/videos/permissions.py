"""Videos permissions module."""
from django.core.exceptions import PermissionDenied
from django.contrib.auth.mixins import UserPassesTestMixin
from videos.models import LiveStream


def can_manage_live_stream(user: object, stream: LiveStream) -> bool:
    """Check if user can manage live stream."""
    if not user or not user.is_authenticated:
        return False
    if user.is_staff:
        return True
    if not hasattr(user, "profile"):
        return False
    return user.profile == stream.creator


class LiveStreamCreatorRequiredMixin(UserPassesTestMixin):
    def test_func(self) -> bool:
        stream = self.get_object()
        user = self.request.user
        if user.is_staff:
            return True
        if not hasattr(user, "profile"):
            return False
        return user.profile == stream.creator
    def handle_no_permission(self):
        raise PermissionDenied("You do not own this stream")
