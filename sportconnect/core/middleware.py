import logging
import re

from django.conf import settings
from django.contrib.auth.views import redirect_to_login
from django.shortcuts import render
from django.utils.deprecation import MiddlewareMixin

logger = logging.getLogger("sportconnect.core")

EXEMPT_PREFIXES = (
    "/admin",
    "/static",
    "/media",
    "/accounts/login",
    "/accounts/logout",
)


class MaintenanceModeMiddleware:
    """Show a maintenance page to non-staff users when enabled."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if getattr(settings, "SPORTCONNECT_MAINTENANCE_MODE", False):
            user = request.user
            if not (user.is_authenticated and user.is_staff):
                if not request.path.startswith(EXEMPT_PREFIXES):
                    return render(request, "maintenance.html", status=503)
        return self.get_response(request)


class LoginWallMiddleware(MiddlewareMixin):
    """Default-deny login gate.

    Anonymous requests are redirected to LOGIN_URL unless the resolved path
    matches one of settings.LOGIN_EXEMPT_URLS (matched against path_info) or
    the view opts out via the ``login_not_required`` decorator
    (``view_func.login_required = False``).
    """

    def __init__(self, get_response):
        super().__init__(get_response)
        self.exempt_urls = [
            re.compile(pattern)
            for pattern in getattr(settings, "LOGIN_EXEMPT_URLS", [])
        ]

    def process_view(self, request, view_func, view_args, view_kwargs):
        if request.user.is_authenticated:
            return None
        if getattr(view_func, "login_required", True) is False:
            return None
        if any(pattern.match(request.path_info) for pattern in self.exempt_urls):
            return None
        login_url = getattr(view_func, "login_url", None) or settings.LOGIN_URL
        redirect_field_name = getattr(
            view_func, "redirect_field_name", "next"
        )
        return redirect_to_login(
            request.get_full_path(), login_url, redirect_field_name
        )
