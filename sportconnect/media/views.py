from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from core.view_mixins import apply_search, status_tab_context

from .forms import MediaAssetForm, MediaAssetUpdateForm
from .models import MediaAsset, MediaProcessingJob
from .selectors import storage_usage_summary
from .services import queue_video_trim


def storage_dashboard(request):
    if not request.user.is_staff:
        from django.core.exceptions import PermissionDenied
        raise PermissionDenied
    return render(
        request,
        "media/storage_dashboard.html",
        {"usage": storage_usage_summary()},
    )


class MediaAssetListView(LoginRequiredMixin, ListView):
    model = MediaAsset
    paginate_by = 24
    context_object_name = "mediaasset_list"

    def get_queryset(self):
        from django.db.models import OuterRef, Subquery

        latest_job = MediaProcessingJob.objects.filter(
            asset=OuterRef("pk")
        ).order_by("-created_at")
        queryset = (
            MediaAsset.objects.select_related("owner")
            .annotate(
                latest_job_status=Subquery(latest_job.values("status")[:1]),
                latest_job_error=Subquery(
                    latest_job.values("error_message")[:1]
                ),
            )
        )
        if not self.request.user.is_staff:
            queryset = queryset.filter(owner=self.request.user)
        queryset = apply_search(
            queryset, self.request, ["alt_text", "mime_type", "owner__username"]
        )
        self._base_qs = queryset
        status = self.request.GET.get("status", "")
        if status in MediaAsset.Status.values:
            queryset = queryset.filter(status=status)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            status_tab_context(
                self._base_qs,
                self.request.GET.get("status", ""),
                MediaAsset.Status.choices,
            )
        )
        return context


class MediaAssetCreateView(LoginRequiredMixin, CreateView):
    model = MediaAsset
    form_class = MediaAssetForm
    context_object_name = "mediaasset"

    def form_valid(self, form):
        asset = form.save(commit=False)
        asset.owner = self.request.user
        uploaded = form.cleaned_data.get("file")
        if uploaded:
            asset.mime_type = uploaded.content_type or ""
        asset.save()
        MediaProcessingJob.objects.create(asset=asset, kind="thumbnail")
        messages.success(self.request, "Media uploaded.")
        return redirect("media:mediaasset_detail", pk=asset.pk)


class MediaAssetDetailView(LoginRequiredMixin, DetailView):
    model = MediaAsset
    context_object_name = "mediaasset"

    def get_queryset(self):
        queryset = MediaAsset.objects.select_related("owner").prefetch_related(
            "renditions", "processing_jobs"
        )
        if not self.request.user.is_staff:
            queryset = queryset.filter(owner=self.request.user)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["latest_job"] = self.object.processing_jobs.first()
        return context


class MediaAssetUpdateView(LoginRequiredMixin, UpdateView):
    model = MediaAsset
    form_class = MediaAssetUpdateForm
    context_object_name = "mediaasset"

    def get_queryset(self):
        queryset = MediaAsset.objects.all()
        if not self.request.user.is_staff:
            queryset = queryset.filter(owner=self.request.user)
        return queryset

    def form_valid(self, form):
        messages.success(self.request, "Media updated.")
        return super().form_valid(form)


@require_POST
def asset_trim(request, pk):
    """Queue a video_trim job for a video asset owned by the user."""
    asset = get_object_or_404(MediaAsset, pk=pk)
    if asset.owner_id != request.user.pk and not request.user.is_staff:
        from django.core.exceptions import PermissionDenied
        raise PermissionDenied
    if not (asset.mime_type or "").startswith("video/"):
        messages.error(request, "Only video assets can be trimmed.")
        return redirect("media:mediaasset_detail", pk=asset.pk)
    try:
        start = float(request.POST.get("start", 0) or 0)
        end = request.POST.get("end") or None
    except ValueError:
        messages.error(request, "Trim values must be numbers (seconds).")
        return redirect("media:mediaasset_detail", pk=asset.pk)
    queue_video_trim(asset, start, end)
    messages.success(request, "Trim queued — the video will be updated when processing finishes.")
    return redirect("media:mediaasset_detail", pk=asset.pk)


class MediaAssetDeleteView(LoginRequiredMixin, DeleteView):
    model = MediaAsset
    context_object_name = "mediaasset"
    success_url = reverse_lazy("media:mediaasset_list")

    def get_queryset(self):
        queryset = MediaAsset.objects.all()
        if not self.request.user.is_staff:
            queryset = queryset.filter(owner=self.request.user)
        return queryset

    def delete(self, request, *args, **kwargs):
        self.object.file.delete(save=False)
        return super().delete(request, *args, **kwargs)
