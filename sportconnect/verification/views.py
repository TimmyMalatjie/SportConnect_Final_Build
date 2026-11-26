import os

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from core.view_mixins import apply_search, status_tab_context

from .forms import VerificationDocumentForm, VerificationRequestForm, VerificationReviewForm
from .models import VerificationDocument, VerificationRequest
from .permissions import can_view_verification_document
from .services import approve_request, reject_request


class VerificationRequestListView(LoginRequiredMixin, ListView):
    model = VerificationRequest
    paginate_by = 20
    context_object_name = "verificationrequest_list"

    def get_queryset(self):
        queryset = VerificationRequest.objects.filter(
            user=self.request.user
        ).prefetch_related("documents")
        queryset = apply_search(queryset, self.request, ["kind", "review_note"])
        self._base_qs = queryset
        status = self.request.GET.get("status", "")
        if status in VerificationRequest.Status.values:
            queryset = queryset.filter(status=status)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            status_tab_context(
                self._base_qs,
                self.request.GET.get("status", ""),
                VerificationRequest.Status.choices,
            )
        )
        return context


class VerificationRequestCreateView(LoginRequiredMixin, CreateView):
    model = VerificationRequest
    form_class = VerificationRequestForm

    def form_valid(self, form):
        form.instance.user = self.request.user
        return super().form_valid(form)

    def get_success_url(self):
        return reverse(
            "verification:verificationrequest_detail",
            kwargs={"public_id": self.object.public_id},
        )


class VerificationRequestUpdateView(LoginRequiredMixin, UpdateView):
    model = VerificationRequest
    form_class = VerificationRequestForm
    template_name = "verification/verificationrequest_form.html"
    slug_field = "public_id"
    slug_url_kwarg = "public_id"

    def get_queryset(self):
        return VerificationRequest.objects.filter(
            user=self.request.user,
            status=VerificationRequest.Status.PENDING,
        )

    def get_success_url(self):
        return reverse(
            "verification:verificationrequest_detail",
            kwargs={"public_id": self.object.public_id},
        )


class VerificationRequestDeleteView(LoginRequiredMixin, DeleteView):
    model = VerificationRequest
    template_name = "verification/verificationrequest_confirm_delete.html"
    slug_field = "public_id"
    slug_url_kwarg = "public_id"
    success_url = reverse_lazy("verification:verificationrequest_list")

    def get_queryset(self):
        return VerificationRequest.objects.filter(
            user=self.request.user,
            status=VerificationRequest.Status.PENDING,
        ).prefetch_related("documents")

    @transaction.atomic
    def form_valid(self, form):
        files = [
            (document.file.storage, document.file.name)
            for document in self.object.documents.all()
            if document.file
        ]
        response = super().form_valid(form)
        for storage, name in files:
            transaction.on_commit(
                lambda storage=storage, name=name: storage.delete(name)
            )
        return response


@login_required
def verificationrequest_detail(request, public_id):
    request_obj = get_object_or_404(
        VerificationRequest.objects.prefetch_related("documents"),
        public_id=public_id,
        user=request.user,
    )
    if request.method == "POST" and request_obj.status != VerificationRequest.Status.PENDING:
        messages.error(request, "Documents can only be added to pending requests.")
        return redirect(
            "verification:verificationrequest_detail",
            public_id=request_obj.public_id,
        )
    document_form = (
        VerificationDocumentForm()
        if request_obj.status == VerificationRequest.Status.PENDING
        else None
    )
    if request.method == "POST":
        document_form = VerificationDocumentForm(request.POST, request.FILES)
        if document_form.is_valid():
            doc = document_form.save(commit=False)
            doc.request = request_obj
            doc.save()
            messages.success(request, "Document uploaded.")
            return redirect(
                "verification:verificationrequest_detail",
                public_id=request_obj.public_id,
            )
    return render(
        request,
        "verification/verificationrequest_detail.html",
        {"verificationrequest": request_obj, "document_form": document_form},
    )


@login_required
def verification_document_download(request, public_id):
    document = get_object_or_404(
        VerificationDocument.objects.select_related("request", "request__user"),
        public_id=public_id,
    )
    if not can_view_verification_document(request.user, document):
        raise PermissionDenied("You cannot access this verification document.")
    try:
        file_handle = document.file.open("rb")
    except FileNotFoundError as exc:
        raise Http404("Verification document not found.") from exc
    return FileResponse(
        file_handle,
        as_attachment=True,
        filename=os.path.basename(document.file.name),
    )


@staff_member_required
def verification_queue(request):
    pending = VerificationRequest.objects.filter(
        status=VerificationRequest.Status.PENDING
    ).select_related("user").prefetch_related("documents")
    return render(
        request,
        "verification/verification_queue.html",
        {"verificationrequest_list": pending, "review_form": VerificationReviewForm()},
    )


@staff_member_required
@require_POST
def verification_review(request, public_id):
    request_obj = get_object_or_404(
        VerificationRequest,
        public_id=public_id,
        status=VerificationRequest.Status.PENDING,
    )
    form = VerificationReviewForm(request.POST)
    if form.is_valid():
        action = form.cleaned_data["action"]
        note = form.cleaned_data.get("note", "")
        if action == "approve":
            approve_request(request_obj, request.user)
            messages.success(request, "Verification request approved.")
        else:
            reject_request(request_obj, request.user, note=note)
            messages.success(request, "Verification request rejected.")
    else:
        messages.error(request, "Choose an action and correct the review form.")
    return redirect("verification:verification_queue")


verificationrequest_list = VerificationRequestListView.as_view()
verificationrequest_create = VerificationRequestCreateView.as_view()
verificationrequest_update = VerificationRequestUpdateView.as_view()
verificationrequest_delete = VerificationRequestDeleteView.as_view()
