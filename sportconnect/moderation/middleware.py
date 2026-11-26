import logging

from django.db.models import Q
from django.shortcuts import render
from django.utils import timezone

from .models import Suspension

logger = logging.getLogger("sportconnect.moderation")


class SuspensionCheckMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = request.user
        exempt = (
            request.path.startswith("/admin")
            or request.path.startswith("/moderation/appeals")
            or request.path.endswith("/appeal/")
            or request.path.startswith("/accounts/logout")
        )
        if user.is_authenticated and not exempt:
            suspended = Suspension.objects.filter(
                user=user, is_active=True, starts_at__lte=timezone.now()
            ).filter(Q(ends_at__isnull=True) | Q(ends_at__gt=timezone.now())).exists()
            if suspended:
                from .models import ModerationCase

                appealable_case = (
                    ModerationCase.objects.filter(
                        subject_user=request.user,
                        status__in=[
                            ModerationCase.Status.ACTIONED,
                            ModerationCase.Status.ESCALATED,
                        ],
                    )
                    .order_by("-created_at")
                    .first()
                )
                return render(
                    request,
                    "moderation/suspended.html",
                    {"appealable_case": appealable_case},
                    status=403,
                )
        return self.get_response(request)
