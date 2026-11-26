"""Shared view mixins for the standard CRUD patterns used across apps."""

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db.models import Count
from django.http import HttpResponse, JsonResponse
from django.template.loader import render_to_string


def render_partial_response(request, template_name, context=None, status=200):
    """Render ``template_name`` to an HTML fragment for quick-action endpoints.

    Quick-action views should call this when the request asks for a fragment
    (``?partial=1`` or ``X-Requested-With: XMLHttpRequest`` / JSON accept)
    and fall back to a normal redirect otherwise. The JS in
    ``static/core/js/quick_actions.js`` / ``inline_edit.js`` swaps the
    returned markup into the target region.
    """
    wants_fragment = (
        request.GET.get("partial") == "1"
        or request.headers.get("X-Requested-With") == "XMLHttpRequest"
        or "application/json" in request.headers.get("Accept", "")
    )
    if not wants_fragment:
        return None
    html = render_to_string(template_name, context or {}, request=request)
    return HttpResponse(html, status=status)


def json_partial_response(html, message="", status=200):
    """JSON envelope for quick-action endpoints: {"html": ..., "message": ...}."""
    return JsonResponse({"html": html, "message": message}, status=status)


def status_tab_context(queryset, selected, choices):
    """Build {param, current, items} context for ``includes/_status_tabs.html``.

    ``queryset`` must be the base queryset *before* status filtering (counts
    are computed across all rows). ``choices`` is an iterable of
    ``(value, label)`` pairs — typically ``Model.Status.choices``.
    """
    counts = {
        row["status"]: row["n"]
        for row in queryset.values("status").annotate(n=Count("pk"))
    }
    valid = dict(choices)
    return {
        "param": "status",
        "current": selected if selected in valid else "",
        "items": [
            {"value": value, "label": label, "count": counts.get(value, 0)}
            for value, label in choices
        ],
    }


def apply_search(queryset, request, fields, param="q"):
    """Filter ``queryset`` by ``?<param>=`` with ``icontains`` OR across ``fields``.

    Use inside any ``get_queryset`` (CBV or FBV) — unlike
    ``SearchableListMixin`` this composes with views that already
    override ``get_queryset``. ``fields`` are model field lookups
    (``__`` allowed, e.g. ``"service__name"``).
    """
    term = request.GET.get(param, "").strip()
    if not term or not fields:
        return queryset
    from django.db.models import Q

    condition = Q()
    for field in fields:
        condition |= Q(**{f"{field}__icontains": term})
    return queryset.filter(condition)


class SearchableListMixin:
    """Filter ``get_queryset()`` by ``?q=`` across ``search_fields``.

    Works for any ``MultipleObjectMixin``-style view (ListView, custom
    ``get_queryset`` CBVs). Set ``search_fields`` to model field names —
    each is matched with ``icontains`` and OR-ed. ``search_param``
    defaults to ``"q"`` (the canonical param used by
    ``includes/_search_bar.html``). The current term is exposed to
    templates as ``q``.
    """

    search_fields = ()
    search_param = "q"

    def get_search_term(self):
        return self.request.GET.get(self.search_param, "").strip()

    def get_queryset(self):
        queryset = super().get_queryset()
        term = self.get_search_term()
        if term and self.search_fields:
            from django.db.models import Q

            condition = Q()
            for field in self.search_fields:
                condition |= Q(**{f"{field}__icontains": term})
            queryset = queryset.filter(condition)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.setdefault("q", self.get_search_term())
        return context


class SuccessMessageMixin:
    """Flash ``success_message`` after a successful form_valid/POST."""

    success_message = None

    def form_valid(self, form):
        response = super().form_valid(form)
        if self.success_message:
            messages.success(self.request, self.success_message)
        return response


class OwnerScopedQuerysetMixin:
    """Restrict get_queryset() to rows owned by the request user.

    Set ``owner_field`` to the FK name on the model (supports ``__`` lookups,
    e.g. ``"service__owner"`` or ``"user"``). Combine with LoginRequiredMixin.
    """

    owner_field = "owner"

    def get_queryset(self):
        queryset = super().get_queryset()
        return queryset.filter(**{self.owner_field: self.request.user})


class ObjectPermissionMixin:
    """Fetch the object once in ``dispatch`` and gate on ``check_object_permission``.

    For DetailView-style CBVs (Detail/Update/Delete) whose permission depends
    on the fetched object. Place after auth mixins and before the concrete
    view::

        class TrialSessionUpdateView(LoginRequiredMixin, ObjectPermissionMixin, UpdateView):
            def check_object_permission(self, obj):
                return _can_manage(obj.post, self.request.user)

    ``get_object()`` is cached per request so ``dispatch`` + the handler don't
    double-fetch. Override ``permission_denied`` to customize the failure
    (default raises ``PermissionDenied``). ``check_object_permission`` fails
    closed — the mixin denies unless the subclass returns True.
    """

    def get_object(self, queryset=None):
        if not hasattr(self, "_sc_object"):
            self._sc_object = super().get_object(queryset)
        return self._sc_object

    def dispatch(self, request, *args, **kwargs):
        self.object = self.get_object()
        if not self.check_object_permission(self.object):
            self.permission_denied()
        return super().dispatch(request, *args, **kwargs)

    def check_object_permission(self, obj):
        """Return True to allow access. Default denies (fail closed)."""
        return False

    def permission_denied(self):
        raise PermissionDenied("You do not have permission to access this resource")


class ObjectSuccessUrlMixin:
    """Redirect to a URL derived from ``self.object`` after a successful POST.

    Set ``success_url_path`` to a dotted path resolved on ``self.object`` —
    the final attribute may be a callable (``"get_absolute_url"``), a URL
    string, or a ``reverse``-able name. Falls back to
    ``super().get_success_url()`` when ``self.object`` is unset or no path
    is configured. Pair with ``ObjectPermissionMixin`` for detail views::

        class TrialSessionUpdateView(_PostChildManagerRequiredMixin, UpdateView):
            success_url_path = "post.get_absolute_url"
    """

    success_url_path = None

    def get_success_url(self):
        obj = getattr(self, "object", None)
        path = self.success_url_path
        if obj is not None and path:
            target = obj
            for part in path.split("."):
                target = getattr(target, part)
            return target() if callable(target) else target
        return super().get_success_url()
