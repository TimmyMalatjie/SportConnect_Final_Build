from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from .forms import ReleaseNoteForm
from .models import ReleaseNote
from .permissions import can_manage_releasenotes
from .services import (
    archive_releasenote,
    list_releasenotes_for,
    publish_releasenote,
    record_release_view,
    unpublish_releasenote,
)


class ReleaseNoteListView(ListView):
    model = ReleaseNote
    paginate_by = 20
    context_object_name = "releasenote_list"
    template_name = "releases/releasenote_list.html"

    def get_queryset(self):
        qs = list_releasenotes_for(self.request.user)
        if self.request.user.is_authenticated and self.request.user.is_staff:
            qs = ReleaseNote.objects.all()
        q = self.request.GET.get("q", "").strip()
        if q:
            qs = qs.filter(title__icontains=q)
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["can_manage"] = can_manage_releasenotes(self.request.user)
        return context


class ReleaseNoteDetailView(DetailView):
    model = ReleaseNote
    context_object_name = "releasenote"
    template_name = "releases/releasenote_detail.html"
    slug_field = "slug"
    slug_url_kwarg = "slug"

    def get_queryset(self):
        if self.request.user.is_authenticated and self.request.user.is_staff:
            return ReleaseNote.objects.all()
        return list_releasenotes_for(self.request.user)

    def get(self, request, *args, **kwargs):
        response = super().get(request, *args, **kwargs)
        if request.user.is_authenticated:
            record_release_view(request.user, self.object)
        return response

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["can_manage"] = can_manage_releasenotes(self.request.user)
        return context


class ReleaseNoteCreateView(LoginRequiredMixin, CreateView):
    model = ReleaseNote
    form_class = ReleaseNoteForm
    template_name = "releases/releasenote_form.html"
    success_url = reverse_lazy("releases:releasenote_list")

    def dispatch(self, request, *args, **kwargs):
        if not can_manage_releasenotes(request.user):
            messages.error(request, "Only staff can publish release notes.")
            return redirect("releases:releasenote_list")
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        form.instance.author = self.request.user
        response = super().form_valid(form)
        messages.success(self.request, "Release note saved as draft.")
        return response


class ReleaseNoteUpdateView(LoginRequiredMixin, UpdateView):
    model = ReleaseNote
    form_class = ReleaseNoteForm
    template_name = "releases/releasenote_form.html"
    slug_field = "slug"
    slug_url_kwarg = "slug"
    success_url = reverse_lazy("releases:releasenote_list")

    def dispatch(self, request, *args, **kwargs):
        if not can_manage_releasenotes(request.user):
            messages.error(request, "Only staff can edit release notes.")
            return redirect("releases:releasenote_list")
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Release note updated.")
        return response


@login_required
@require_POST
def releasenote_publish(request, slug):
    if not can_manage_releasenotes(request.user):
        messages.error(request, "Only staff can publish release notes.")
        return redirect("releases:releasenote_list")
    note = get_object_or_404(ReleaseNote, slug=slug)
    publish_releasenote(note, author=request.user)
    messages.success(request, f"“{note.title}” is now published.")
    return redirect("releases:releasenote_detail", slug=note.slug)


@login_required
@require_POST
def releasenote_unpublish(request, slug):
    if not can_manage_releasenotes(request.user):
        messages.error(request, "Only staff can unpublish release notes.")
        return redirect("releases:releasenote_list")
    note = get_object_or_404(ReleaseNote, slug=slug)
    unpublish_releasenote(note)
    messages.success(request, f"“{note.title}” moved back to draft.")
    return redirect("releases:releasenote_detail", slug=note.slug)


@login_required
@require_POST
def releasenote_archive(request, slug):
    if not can_manage_releasenotes(request.user):
        messages.error(request, "Only staff can archive release notes.")
        return redirect("releases:releasenote_list")
    note = get_object_or_404(ReleaseNote, slug=slug)
    archive_releasenote(note)
    messages.success(request, f"“{note.title}” archived.")
    return redirect("releases:releasenote_list")
