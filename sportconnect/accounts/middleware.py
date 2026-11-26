import logging

from django.contrib.auth import logout
from django.shortcuts import redirect, render

logger = logging.getLogger("sportconnect.accounts")

EXEMPT_PREFIXES = (
    "/admin",
    "/static",
    "/media",
    "/accounts/login",
    "/accounts/logout",
    "/accounts/account-locked",
    "/accounts/account-deleted",
)


class AccountStateMiddleware:
    """Block locked/deleted accounts and show dedicated screens."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = request.user
        if user.is_authenticated and not request.path.startswith(EXEMPT_PREFIXES):
            if getattr(user, "deleted_at", None):
                logout(request)
                return render(
                    request, "registration/account_deleted.html", status=410
                )
            if getattr(user, "is_locked", False):
                return render(
                    request,
                    "registration/account_locked.html",
                    {"user": user},
                    status=403,
                )
        return self.get_response(request)


ONBOARDING_EXEMPT_PREFIXES = (
    "/accounts/onboarding",
    "/accounts/logout",
    "/accounts/login",
    "/accounts/verify-email",
    "/admin",
    "/static",
    "/media",
    "/api",
)


class OnboardingRequiredMiddleware:
    """Send authenticated users through onboarding before the rest of the app."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = request.user
        if (
            user.is_authenticated
            and user.onboarding_completed_at is None
            and not request.path.startswith(ONBOARDING_EXEMPT_PREFIXES)
        ):
            return redirect("accounts:onboarding")
        return self.get_response(request)
