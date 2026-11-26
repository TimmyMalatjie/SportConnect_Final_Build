from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.views.decorators.http import require_http_methods
from django.utils import timezone
from datetime import timedelta
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from core.view_mixins import apply_search

from .forms import EndorsementForm, ReviewForm, ReviewResponseForm, TestimonialForm
from .models import Endorsement, Review, ReviewResponse, Testimonial


class ReviewListView(ListView):
    model = Review
    paginate_by = 20
    context_object_name = "review_list"

    def get_queryset(self):
        return apply_search(
            Review.objects.filter(is_published=True).select_related(
                "reviewer", "reviewee", "response"
            ),
            self.request,
            ["body", "title", "reviewee__username", "reviewee__first_name"],
        )


class MyReviewsListView(LoginRequiredMixin, ListView):
    model = Review
    paginate_by = 20
    context_object_name = "review_list"
    template_name = "reputation/myreviews_list.html"

    def get_queryset(self):
        queryset = apply_search(
            Review.objects.filter(reviewee=self.request.user).select_related(
                "reviewer", "response"
            ),
            self.request,
            ["body", "title", "reviewer__username"],
        )
        self._base_qs = queryset
        published = self.request.GET.get("published", "")
        if published in ("1", "0"):
            queryset = queryset.filter(is_published=(published == "1"))
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        published = self.request.GET.get("published", "")
        counts = {
            row["is_published"]: row["n"]
            for row in self._base_qs.values("is_published").annotate(n=Count("pk"))
        }
        context.update(
            {
                "param": "published",
                "current": published if published in ("1", "0") else "",
                "items": [
                    {"value": "1", "label": "Published", "count": counts.get(True, 0)},
                    {"value": "0", "label": "Hidden", "count": counts.get(False, 0)},
                ],
            }
        )
        return context


class MyWrittenReviewsListView(LoginRequiredMixin, ListView):
    model = Review
    paginate_by = 20
    context_object_name = "review_list"
    template_name = "reputation/mywrittenreviews_list.html"

    def get_queryset(self):
        queryset = Review.objects.filter(reviewer=self.request.user).select_related(
            "reviewee", "response"
        )
        queryset = apply_search(queryset, self.request, ["body", "title", "reviewee__username"])
        self._base_qs = queryset
        published = self.request.GET.get("published", "")
        if published in ("1", "0"):
            queryset = queryset.filter(is_published=(published == "1"))
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        published = self.request.GET.get("published", "")
        counts = {
            row["is_published"]: row["n"]
            for row in self._base_qs.values("is_published").annotate(n=Count("pk"))
        }
        context.update(
            {
                "param": "published",
                "current": published if published in ("1", "0") else "",
                "items": [
                    {"value": "1", "label": "Published", "count": counts.get(True, 0)},
                    {"value": "0", "label": "Drafts", "count": counts.get(False, 0)},
                ],
            }
        )
        return context


class ReviewDetailView(DetailView):
    model = Review
    context_object_name = "review"

    def get_queryset(self):
        queryset = Review.objects.select_related("reviewer", "reviewee", "response")
        if self.request.user.is_staff:
            return queryset
        if self.request.user.is_authenticated:
            return queryset.filter(
                Q(is_published=True)
                | Q(reviewer=self.request.user)
                | Q(reviewee=self.request.user)
            )
        return queryset.filter(is_published=True)


class ReviewCreateView(LoginRequiredMixin, CreateView):
    model = Review
    form_class = ReviewForm
    template_name = "reputation/review_form.html"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def form_valid(self, form):
        form.instance.reviewer = self.request.user
        messages.success(self.request, "Review submitted.")
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("reputation:review_detail", kwargs={"pk": self.object.pk})


class ReviewUpdateView(LoginRequiredMixin, UpdateView):
    model = Review
    form_class = ReviewForm
    template_name = "reputation/review_form.html"

    def get_queryset(self):
        return Review.objects.filter(reviewer=self.request.user)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def get_success_url(self):
        return reverse("reputation:review_detail", kwargs={"pk": self.object.pk})


class ReviewDeleteView(LoginRequiredMixin, DeleteView):
    model = Review
    template_name = "reputation/review_confirm_delete.html"
    success_url = reverse_lazy("reputation:mywrittenreviews_list")

    def get_queryset(self):
        return Review.objects.filter(reviewer=self.request.user)


@login_required
@require_http_methods(["GET", "POST"])
def review_respond(request, pk):
    queryset = Review.objects.select_related("reviewee", "response")
    if not request.user.is_staff:
        queryset = queryset.filter(reviewee=request.user)
    review = get_object_or_404(queryset, pk=pk)
    response_obj = ReviewResponse.objects.filter(review=review).first()
    form = ReviewResponseForm(request.POST or None, instance=response_obj)
    if request.method == "POST":
        if form.is_valid():
            response_obj = form.save(commit=False)
            response_obj.review = review
            response_obj.author = request.user
            response_obj.save()
            messages.success(request, "Response saved.")
            return redirect("reputation:review_detail", pk=review.pk)
    return render(
        request,
        "reputation/reviewresponse_form.html",
        {"form": form, "review": review},
    )


class EndorsementCreateView(LoginRequiredMixin, CreateView):
    model = Endorsement
    form_class = EndorsementForm
    success_url = "/reputation/endorsements/new/"

    def form_valid(self, form):
        recent = Endorsement.objects.filter(
            endorser=self.request.user,
            endorsee=form.cleaned_data["endorsee"],
            skill=form.cleaned_data["skill"],
            created_at__gte=timezone.now() - timedelta(days=30),
        ).exists()
        if recent:
            form.add_error("skill", "You recently endorsed this skill. Please wait 30 days.")
            return super().form_invalid(form)
        form.instance.endorser = self.request.user
        return super().form_valid(form)


class EndorsementDeleteView(LoginRequiredMixin, DeleteView):
    model = Endorsement
    template_name = "reputation/endorsement_confirm_delete.html"
    success_url = reverse_lazy("profiles:profile_list")

    def get_queryset(self):
        return Endorsement.objects.filter(endorser=self.request.user)

    def get_success_url(self):
        endorsee = self.object.endorsee
        profile = getattr(endorsee, "profile", None)
        if profile:
            return profile.get_absolute_url()
        return reverse_lazy("profiles:profile_list")


class TestimonialListView(LoginRequiredMixin, ListView):
    model = Testimonial
    paginate_by = 20
    context_object_name = "testimonial_list"

    def get_queryset(self):
        return apply_search(
            Testimonial.objects.filter(subject=self.request.user).select_related("author"),
            self.request,
            ["body", "author__username"],
        )


class TestimonialCreateView(LoginRequiredMixin, CreateView):
    model = Testimonial
    form_class = TestimonialForm
    success_url = "/reputation/testimonials/"

    def form_valid(self, form):
        form.instance.author = self.request.user
        messages.success(self.request, "Testimonial submitted.")
        return super().form_valid(form)


class TestimonialUpdateView(LoginRequiredMixin, UpdateView):
    model = Testimonial
    form_class = TestimonialForm
    template_name = "reputation/testimonial_form.html"
    success_url = "/reputation/testimonials/"

    def get_queryset(self):
        return Testimonial.objects.filter(author=self.request.user)


class TestimonialDeleteView(LoginRequiredMixin, DeleteView):
    model = Testimonial
    template_name = "reputation/testimonial_confirm_delete.html"
    success_url = "/reputation/testimonials/"

    def get_queryset(self):
        return Testimonial.objects.filter(author=self.request.user)


review_list = ReviewListView.as_view()
myreviews_list = MyReviewsListView.as_view()
mywrittenreviews_list = MyWrittenReviewsListView.as_view()
review_detail = ReviewDetailView.as_view()
review_create = ReviewCreateView.as_view()
review_update = ReviewUpdateView.as_view()
review_delete = ReviewDeleteView.as_view()
endorsement_create = EndorsementCreateView.as_view()
testimonial_list = TestimonialListView.as_view()
testimonial_create = TestimonialCreateView.as_view()
