from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.generic import DetailView, ListView, UpdateView

from core.view_mixins import apply_search

from .forms import NotificationPreferenceForm
from .models import DeviceToken, Notification, NotificationPreference


class NotificationListView(LoginRequiredMixin, ListView):
    model = Notification
    paginate_by = 20
    context_object_name = "notification_list"

    def get_queryset(self):
        queryset = apply_search(
            Notification.objects.filter(
                recipient=self.request.user
            ).select_related("actor"),
            self.request,
            ["title", "body", "actor__username"],
        )
        self._base_qs = queryset
        read = self.request.GET.get("read", "")
        if read == "unread":
            queryset = queryset.filter(is_read=False)
        elif read == "read":
            queryset = queryset.filter(is_read=True)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        base = self._base_qs
        context["unread_count"] = base.filter(is_read=False).count()
        read = self.request.GET.get("read", "")
        context.update(
            {
                "param": "read",
                "current": read if read in ("unread", "read") else "",
                "items": [
                    {"value": "unread", "label": "Unread", "count": base.filter(is_read=False).count()},
                    {"value": "read", "label": "Read", "count": base.filter(is_read=True).count()},
                ],
            }
        )
        return context


class NotificationDetailView(LoginRequiredMixin, DetailView):
    model = Notification
    context_object_name = "notification"
    slug_field = "public_id"
    slug_url_kwarg = "public_id"

    def get_queryset(self):
        return Notification.objects.filter(recipient=self.request.user)

    def get_object(self, queryset=None):
        obj = super().get_object(queryset)
        if not obj.is_read:
            obj.is_read = True
            obj.read_at = timezone.now()
            obj.save(update_fields=["is_read", "read_at", "updated_at"])
        return obj


class NotificationPreferenceUpdateView(LoginRequiredMixin, UpdateView):
    model = NotificationPreference
    form_class = NotificationPreferenceForm
    template_name = "notifications/notificationpreference_form.html"
    success_url = reverse_lazy("notifications:notificationpreference_update")

    def get_object(self, queryset=None):
        preference, _ = NotificationPreference.objects.get_or_create(
            user=self.request.user
        )
        return preference

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["device_tokens"] = DeviceToken.objects.filter(
            user=self.request.user, is_active=True
        ).order_by("-last_seen_at")
        return context

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Notification preferences saved.")
        return response


@login_required
def notificationpreference_reset(request):
    if request.method == "POST":
        NotificationPreference.objects.filter(user=request.user).delete()
        messages.success(request, "Notification preferences reset to defaults.")
    return redirect("notifications:notificationpreference_update")


@login_required
def devicetoken_revoke(request, pk):
    token = get_object_or_404(
        DeviceToken, pk=pk, user=request.user, is_active=True
    )
    if request.method == "POST":
        token.is_active = False
        token.save(update_fields=["is_active", "updated_at"])
        messages.success(request, "Device removed from push notifications.")
    return redirect("notifications:notificationpreference_update")


@login_required
def notification_mark_read(request, public_id):
    notification = get_object_or_404(
        Notification, public_id=public_id, recipient=request.user
    )
    if request.method == "POST" and not notification.is_read:
        notification.is_read = True
        notification.read_at = timezone.now()
        notification.save(update_fields=["is_read", "read_at", "updated_at"])
    return redirect("notifications:notification_list")


@login_required
def notification_mark_all_read(request):
    if request.method == "POST":
        Notification.objects.filter(
            recipient=request.user, is_read=False
        ).update(is_read=True, read_at=timezone.now())
    return redirect("notifications:notification_list")


notification_list = NotificationListView.as_view()
notification_detail = NotificationDetailView.as_view()
notificationpreference_update = NotificationPreferenceUpdateView.as_view()
