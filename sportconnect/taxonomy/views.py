from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import UserPassesTestMixin
from django.contrib.contenttypes.models import ContentType
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from .forms import (
    HashtagForm,
    InterestFilterForm,
    InterestForm,
    SportForm,
    UserInterestCreateForm,
)
from .models import Hashtag, Interest, Sport, UserInterest


class StaffRequiredMixin(UserPassesTestMixin):
    def test_func(self):
        return self.request.user.is_staff


class SportListView(ListView):
    model = Sport
    paginate_by = 20


class SportDetailView(DetailView):
    model = Sport


class SportCreateView(StaffRequiredMixin, CreateView):
    model = Sport
    form_class = SportForm
    success_url = reverse_lazy("taxonomy:sport_list")


class SportUpdateView(StaffRequiredMixin, UpdateView):
    model = Sport
    form_class = SportForm
    success_url = reverse_lazy("taxonomy:sport_list")


class SportDeleteView(StaffRequiredMixin, DeleteView):
    model = Sport
    success_url = reverse_lazy("taxonomy:sport_list")


sport_list = SportListView.as_view()
sport_detail = SportDetailView.as_view()
sport_create = SportCreateView.as_view()
sport_update = SportUpdateView.as_view()
sport_delete = SportDeleteView.as_view()


class InterestListView(ListView):
    model = Interest
    paginate_by = 20

    def get_queryset(self):
        from django.db.models import Q

        self.filter_form = InterestFilterForm(self.request.GET or None)
        queryset = Interest.objects.all()
        if self.filter_form.is_valid():
            search = self.filter_form.cleaned_data["search"].strip()
            category = self.filter_form.cleaned_data["category"]
            if search:
                queryset = queryset.filter(
                    Q(name__icontains=search) | Q(description__icontains=search)
                )
            if category:
                queryset = queryset.filter(category=category)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["filter_form"] = self.filter_form
        return context


class InterestDetailView(DetailView):
    model = Interest

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["followers"] = self.object.user_interests.select_related("user")[:20]
        context["follower_count"] = self.object.user_interests.count()
        if self.request.user.is_authenticated:
            context["is_following"] = UserInterest.objects.filter(
                user=self.request.user,
                interest=self.object,
                sport__isnull=True,
            ).exists()
        else:
            context["is_following"] = False
        return context


class InterestCreateView(StaffRequiredMixin, CreateView):
    model = Interest
    form_class = InterestForm
    success_url = reverse_lazy("taxonomy:interest_list")


class InterestUpdateView(StaffRequiredMixin, UpdateView):
    model = Interest
    form_class = InterestForm
    success_url = reverse_lazy("taxonomy:interest_list")


class InterestDeleteView(StaffRequiredMixin, DeleteView):
    model = Interest
    success_url = reverse_lazy("taxonomy:interest_list")


interest_list = InterestListView.as_view()
interest_detail = InterestDetailView.as_view()
interest_create = InterestCreateView.as_view()
interest_update = InterestUpdateView.as_view()
interest_delete = InterestDeleteView.as_view()


class HashtagListView(ListView):
    model = Hashtag
    paginate_by = 20

    def get_queryset(self):
        queryset = Hashtag.objects.all()
        q = self.request.GET.get("q", "").strip()
        if q:
            queryset = queryset.filter(name__icontains=q)
        return queryset


class HashtagDetailView(DetailView):
    model = Hashtag

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        from posts.models import Post

        posts = Post.objects.published().filter(hashtags=self.object)
        if self.request.user.is_authenticated:
            posts = posts.visible_to(self.request.user)
        else:
            posts = posts.filter(visibility=Post.Visibility.PUBLIC)
        context["posts"] = posts.select_related("author").distinct()[:20]
        context["post_count"] = posts.distinct().count()
        if self.request.user.is_authenticated:
            from connections.models import Follow

            content_type = ContentType.objects.get_for_model(Hashtag)
            context["is_following"] = Follow.objects.filter(
                user=self.request.user,
                content_type=content_type,
                object_id=self.object.pk,
            ).exists()
        else:
            context["is_following"] = False
        return context


class HashtagCreateView(StaffRequiredMixin, CreateView):
    model = Hashtag
    form_class = HashtagForm
    success_url = reverse_lazy("taxonomy:hashtag_list")


class HashtagUpdateView(StaffRequiredMixin, UpdateView):
    model = Hashtag
    form_class = HashtagForm
    success_url = reverse_lazy("taxonomy:hashtag_list")


class HashtagDeleteView(StaffRequiredMixin, DeleteView):
    model = Hashtag
    success_url = reverse_lazy("taxonomy:hashtag_list")


hashtag_list = HashtagListView.as_view()
hashtag_detail = HashtagDetailView.as_view()
hashtag_create = HashtagCreateView.as_view()
hashtag_update = HashtagUpdateView.as_view()
hashtag_delete = HashtagDeleteView.as_view()


@login_required
def my_interests(request):
    if request.method == "POST":
        form = UserInterestCreateForm(request.POST)
        if form.is_valid():
            interest = form.cleaned_data["interest"]
            sport = form.cleaned_data["sport"]
            UserInterest.objects.get_or_create(
                user=request.user,
                interest=interest,
                sport=sport,
            )
            messages.success(request, "Interest saved to your profile.")
            return redirect("taxonomy:my_interests")
    else:
        form = UserInterestCreateForm()
    interests = UserInterest.objects.filter(user=request.user).select_related(
        "interest", "sport"
    )
    return render(
        request,
        "taxonomy/my_interests.html",
        {"form": form, "user_interests": interests},
    )


@login_required
@require_POST
def user_interest_delete(request, pk):
    interest = get_object_or_404(UserInterest, pk=pk, user=request.user)
    interest.delete()
    messages.success(request, "Interest removed from your profile.")
    return redirect("taxonomy:my_interests")


@login_required
@require_POST
def interest_follow(request, pk):
    interest = get_object_or_404(Interest, pk=pk)
    UserInterest.objects.get_or_create(
        user=request.user, interest=interest, sport=None
    )
    messages.success(request, "Interest added to your profile.")
    return redirect(interest.get_absolute_url())


@login_required
@require_POST
def interest_unfollow(request, pk):
    interest = get_object_or_404(Interest, pk=pk)
    UserInterest.objects.filter(
        user=request.user, interest=interest, sport__isnull=True
    ).delete()
    messages.success(request, "Interest removed from your profile.")
    return redirect(interest.get_absolute_url())


@login_required
@require_POST
def hashtag_follow(request, pk):
    hashtag = get_object_or_404(Hashtag, pk=pk)
    from connections.services import follow_target

    follow_target(request.user, hashtag)
    return redirect(hashtag.get_absolute_url())


@login_required
@require_POST
def hashtag_unfollow(request, pk):
    hashtag = get_object_or_404(Hashtag, pk=pk)
    from connections.services import unfollow_target

    unfollow_target(request.user, hashtag)
    return redirect(hashtag.get_absolute_url())
