"""API usage logging middleware.

Writes an ApiUsageLog row for every /api/v1/ request. The authenticated
user/api key is attached by api.views._resolve_api_user via request attrs.
"""
import time

from .models import ApiUsageLog


def parse_user_agent(ua_string):
    """Return a compact {browser, os, device} dict for a UA string."""
    if not ua_string:
        return {}
    try:
        from ua_parser import user_agent_parser

        parsed = user_agent_parser.Parse(ua_string)
    except Exception:
        return {}
    browser = parsed.get("user_agent") or {}
    os_info = parsed.get("os") or {}
    device = parsed.get("device") or {}
    return {
        "browser": browser.get("family") or "",
        "browser_version": browser.get("major") or "",
        "os": os_info.get("family") or "",
        "device": device.get("family") or "",
    }


class ApiUsageMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        start = time.monotonic()
        response = self.get_response(request)
        if "/api/v1/" in request.path or "/api/v2/" in request.path:
            try:
                user = getattr(request, "api_user", None)
                if user is None and getattr(request, "user", None) is not None \
                        and request.user.is_authenticated:
                    user = request.user
                ip = request.META.get("REMOTE_ADDR") or None
                ApiUsageLog.objects.create(
                    api_key=getattr(request, "api_key", None),
                    user=user,
                    path=request.path[:500],
                    method=request.method[:10],
                    status_code=response.status_code,
                    response_ms=int((time.monotonic() - start) * 1000),
                    ip_address=ip,
                    user_agent=parse_user_agent(
                        request.META.get("HTTP_USER_AGENT", "")
                    ),
                )
            except Exception:
                pass
        return response
