import json

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from core.view_mixins import apply_search

from .forms import MediaAssetForm, MediaAssetUpdateForm
from .models import MediaAsset, MediaProcessingJob
from .selectors import storage_usage_summary
from .services import (
    confirm_presigned_upload,
    create_presigned_upload,
    queue_video_trim,
    s3_direct_upload_enabled,
)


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
        if status in MediaProcessingJob.Status.values:
            queryset = queryset.filter(latest_job_status=status)
        return queryset

    def get_context_data(self, **kwargs):
        from django.db.models import Count

        context = super().get_context_data(**kwargs)
        counts = {
            row["latest_job_status"]: row["n"]
            for row in self._base_qs.values("latest_job_status").annotate(
                n=Count("pk")
            )
        }
        context["param"] = "status"
        context["current"] = self.request.GET.get("status", "")
        context["items"] = [
            {
                "value": value,
                "label": label,
                "count": counts.get(value, 0),
            }
            for value, label in MediaProcessingJob.Status.choices
        ]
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


@require_POST
def media_presign(request):
    """JSON endpoint: issue a presigned S3 POST for direct browser upload."""
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Authentication required."}, status=401)
    if not s3_direct_upload_enabled():
        return JsonResponse(
            {"error": "Direct S3 upload is not configured."}, status=503
        )
    try:
        payload = json.loads(request.body or b"{}")
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON body."}, status=400)
    try:
        size = payload.get("size_bytes") or payload.get("size")
        result = create_presigned_upload(
            request.user,
            filename=payload.get("filename", ""),
            content_type=payload.get("content_type", ""),
            size_bytes=int(size) if size else None,
            alt_text=payload.get("alt_text", ""),
        )
    except (ValidationError, ValueError) as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    return JsonResponse(result)


@require_POST
def media_presign_confirm(request, asset_id):
    """JSON endpoint: verify the object exists in S3 and queue processing."""
    asset = get_object_or_404(
        MediaAsset, pk=asset_id, owner=request.user
    )
    try:
        confirm_presigned_upload(asset)
    except FileNotFoundError:
        return JsonResponse(
            {"error": "Upload not found in storage yet."}, status=409
        )
    except ValidationError as exc:
        return JsonResponse({"error": str(exc)}, status=503)
    return JsonResponse(
        {"ok": True, "asset_id": asset.pk, "url": asset.get_absolute_url()}
    )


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
