from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import FileResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from core.view_mixins import OwnerScopedQuerysetMixin, apply_search, status_tab_context

from .export_services import accept_legal_document, generate_data_export, process_data_deletion
from .forms import ConsentRecordForm, DataDeletionRequestForm, PrivacySettingForm
from .models import ConsentRecord, DataDeletionRequest, DataExportRequest, LegalDocument, PrivacySetting


class PrivacySettingUpdateView(LoginRequiredMixin, UpdateView):
    model = PrivacySetting
    form_class = PrivacySettingForm
    template_name = "privacy/privacysetting_form.html"
    success_url = reverse_lazy("privacy:privacysetting_list")

    def get_object(self, queryset=None):
        setting, _ = PrivacySetting.objects.get_or_create(user=self.request.user)
        return setting


class DataExportRequestListView(LoginRequiredMixin, OwnerScopedQuerysetMixin, ListView):
    model = DataExportRequest
    owner_field = "user"
    paginate_by = 20
    context_object_name = "dataexportrequest_list"

    def get_queryset(self):
        queryset = super().get_queryset()
        self._base_qs = queryset
        status = self.request.GET.get("status", "")
        if status in DataExportRequest.Status.values:
            queryset = queryset.filter(status=status)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            status_tab_context(
                self._base_qs,
                self.request.GET.get("status", ""),
                DataExportRequest.Status.choices,
            )
        )
        return context


class DataDeletionRequestListView(LoginRequiredMixin, OwnerScopedQuerysetMixin, ListView):
    model = DataDeletionRequest
    owner_field = "user"
    paginate_by = 20
    context_object_name = "datadeletionrequest_list"

    def get_queryset(self):
        queryset = apply_search(
            super().get_queryset(),
            self.request,
            ["reason"],
        )
        self._base_qs = queryset
        status = self.request.GET.get("status", "")
        if status in DataDeletionRequest.Status.values:
            queryset = queryset.filter(status=status)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            status_tab_context(
                self._base_qs,
                self.request.GET.get("status", ""),
                DataDeletionRequest.Status.choices,
            )
        )
        return context


@login_required
def dataexport_create(request):
    if request.method == "POST":
        export_request = DataExportRequest.objects.create(user=request.user)
        try:
            generate_data_export(export_request)
        except Exception:
            export_request.status = DataExportRequest.Status.FAILED
            export_request.save(update_fields=["status", "updated_at"])
            messages.error(request, "Export failed. Please try again later.")
        else:
            messages.success(request, "Export generated.")
        return redirect("privacy:dataexportrequest_list")
    return render(request, "privacy/dataexportrequest_form.html")


@login_required
def dataexport_download(request, pk):
    export_request = get_object_or_404(
        DataExportRequest.objects.select_related("file"),
        pk=pk,
        user=request.user,
    )
    if export_request.status == DataExportRequest.Status.READY and (
        export_request.expires_at and export_request.expires_at <= timezone.now()
    ):
        export_request.status = DataExportRequest.Status.EXPIRED
        export_request.save(update_fields=["status", "updated_at"])
    if export_request.status != DataExportRequest.Status.READY or not export_request.file:
        messages.error(request, "This export is not available for download.")
        return redirect("privacy:dataexportrequest_list")
    response = FileResponse(
        export_request.file.file.open("rb"),
        as_attachment=True,
        filename=f"sportconnect-export-{export_request.pk}.zip",
    )
    return response


class DataDeletionRequestCreateView(LoginRequiredMixin, CreateView):
    model = DataDeletionRequest
    form_class = DataDeletionRequestForm
    success_url = "/privacy/deletion-requests/"

    def form_valid(self, form):
        form.instance.user = self.request.user
        response = super().form_valid(form)
        try:
            process_data_deletion(self.object)
        except Exception:
            self.object.status = DataDeletionRequest.Status.PENDING
            self.object.save(update_fields=["status", "updated_at"])
            messages.error(
                self.request,
                "Deletion could not be completed. Please contact support.",
            )
        else:
            messages.success(
                self.request,
                "Your data deletion request has been processed.",
            )
        return response


class LegalDocumentListView(ListView):
    model = LegalDocument
    template_name = "privacy/legaldocument_list.html"
    context_object_name = "documents"

    def get_queryset(self):
        return apply_search(
            LegalDocument.objects.exclude(published_at__isnull=True).order_by(
                "-published_at"
            ),
            self.request,
            ["title", "slug", "body"],
        )


class LegalDocumentDetailView(DetailView):
    model = LegalDocument
    template_name = "privacy/legaldocument_detail.html"
    context_object_name = "document"
    slug_field = "slug"
    slug_url_kwarg = "slug"


@login_required
def legal_accept(request, slug):
    document = get_object_or_404(LegalDocument, slug=slug)
    if request.method == "POST":
        accept_legal_document(request.user, document)
        messages.success(request, "Legal document accepted.")
    return redirect("privacy:legaldocument_detail", slug=slug)


class ConsentRecordListView(LoginRequiredMixin, ListView):
    model = ConsentRecord
    template_name = "privacy/consentrecord_list.html"
    context_object_name = "consent_records"

    def get_queryset(self):
        queryset = apply_search(
            ConsentRecord.objects.filter(user=self.request.user),
            self.request,
            ["consent_type", "version"],
        )
        self._base_qs = queryset
        granted = self.request.GET.get("granted", "")
        if granted in ("1", "0"):
            queryset = queryset.filter(is_granted=(granted == "1"))
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        granted = self.request.GET.get("granted", "")
        context.update(
            {
                "param": "granted",
                "current": granted if granted in ("1", "0") else "",
                "items": [
                    {"value": "1", "label": "Granted", "count": self._base_qs.filter(is_granted=True).count()},
                    {"value": "0", "label": "Withdrawn", "count": self._base_qs.filter(is_granted=False).count()},
                ],
            }
        )
        return context


@login_required
def consentrecord_create(request):
    if request.method == "POST":
        form = ConsentRecordForm(request.POST)
        if form.is_valid():
            record = form.save(commit=False)
            record.user = request.user
            record.save()
            messages.success(request, "Consent recorded.")
            return redirect("privacy:consentrecord_list")
    else:
        form = ConsentRecordForm()
    return render(request, "privacy/consentrecord_form.html", {"form": form})


@require_POST
@login_required
def consentrecord_revoke(request, pk):
    record = get_object_or_404(ConsentRecord, pk=pk, user=request.user)
    record.is_granted = False
    record.save(update_fields=["is_granted", "updated_at"])
    messages.success(request, "Consent withdrawn.")
    return redirect("privacy:consentrecord_list")


class PrivacySettingListView(LoginRequiredMixin, ListView):
    model = PrivacySetting
    template_name = "privacy/privacysetting_list.html"
    context_object_name = "privacysetting"

    def get_queryset(self):
        setting, _ = PrivacySetting.objects.get_or_create(user=self.request.user)
        return PrivacySetting.objects.filter(pk=setting.pk)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["privacysetting"] = self.get_queryset().first()
        return context


class PrivacySettingDetailView(LoginRequiredMixin, DetailView):
    model = PrivacySetting
    template_name = "privacy/privacysetting_detail.html"
    context_object_name = "privacysetting"

    def get_queryset(self):
        return PrivacySetting.objects.filter(user=self.request.user)

    def get_object(self, queryset=None):
        setting, _ = PrivacySetting.objects.get_or_create(user=self.request.user)
        return setting

privacysetting_list = PrivacySettingListView.as_view()
privacysetting_detail = PrivacySettingDetailView.as_view()
privacysetting_update = PrivacySettingUpdateView.as_view()
dataexportrequest_list = DataExportRequestListView.as_view()
dataexport_create = dataexport_create
datadeletionrequest_list = DataDeletionRequestListView.as_view()
datadeletionrequest_create = DataDeletionRequestCreateView.as_view()
legaldocument_list = LegalDocumentListView.as_view()
legaldocument_detail = LegalDocumentDetailView.as_view()
consentrecord_list = ConsentRecordListView.as_view()
consentrecord_create = consentrecord_create
consentrecord_revoke = consentrecord_revoke
