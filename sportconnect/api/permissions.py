"""API permissions module."""
from django.core.exceptions import PermissionDenied
from django.contrib.auth.mixins import UserPassesTestMixin
from api.models import ApiKey, WebhookEndpoint


def can_manage_api_key(user, api_key: ApiKey) -> bool:
    """Check if user can manage API key."""
    if not user or not user.is_authenticated:
        return False
    if user.is_staff:
        return True
    return api_key.owner_id == user.pk


def can_manage_webhook(user, endpoint: WebhookEndpoint) -> bool:
    """Check if user can manage webhook."""
    if not user or not user.is_authenticated:
        return False
    if user.is_staff:
        return True
    return endpoint.owner_id == user.pk


class ApiKeyOwnerRequiredMixin(UserPassesTestMixin):
    def test_func(self):
        api_key = self.get_object()
        user = self.request.user
        if user.is_staff:
            return True
        if not user.is_authenticated:
            return False
        return api_key.owner_id == user.pk

    def handle_no_permission(self):
        raise PermissionDenied("You do not own this API key")


class WebhookOwnerRequiredMixin(UserPassesTestMixin):
    def test_func(self):
        endpoint = self.get_object()
        user = self.request.user
        if user.is_staff:
            return True
        if not user.is_authenticated:
            return False
        return endpoint.owner_id == user.pk

    def handle_no_permission(self):
        raise PermissionDenied("You do not own this webhook")
