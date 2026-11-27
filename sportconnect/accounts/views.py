import logging

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth import login as auth_login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.contrib.auth.forms import UserChangeForm
from django.urls import reverse, reverse_lazy
from django.views.generic import DeleteView, DetailView, ListView, TemplateView, UpdateView

from django.contrib.auth.views import LoginView

from .forms import (
    OnboardingInterestsForm,
    OnboardingProfileForm,
    SignupForm,
    SportConnectAuthenticationForm,
)
from .models import EmailVerificationToken
from .services import complete_onboarding

User = get_user_model()
logger = logging.getLogger(__name__)


class SignupView(TemplateView):
    template_name = "registration/signup.html"

    def get(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect("discovery:feed")
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["form"] = SignupForm()
        context["ref"] = self.request.GET.get("ref", "")
        return context

    def post(self, request, *args, **kwargs):
        form = SignupForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.signup_role = form.cleaned_data["signup_role"]
            user.save()
            form.save_interests(user)
            referral_code = (request.POST.get("ref") or request.GET.get("ref") or "").strip()
            if referral_code:
                try:
                    from marketing.services import attribute_referral
                    if attribute_referral(referral_code, user):
                        messages.success(request, "Referral applied — welcome aboard!")
                except Exception:
                    logger.exception("Could not attribute referral code %s", referral_code)
            auth_login(request, user)
            messages.success(request, "Welcome to SportConnect!")
            return redirect("accounts:onboarding")
        return self.render_to_response({"form": form, "ref": request.POST.get("ref", "")})


class EmailVerificationConfirmView(LoginRequiredMixin, TemplateView):
    template_name = "registration/email_verification_confirm.html"

    def get(self, request, token, *args, **kwargs):
        verification = get_object_or_404(
            EmailVerificationToken,
            token=token,
            user=request.user,
        )
        if not verification.is_valid():
            messages.error(request, "This verification link has expired.")
            return redirect("discovery:feed")
        request.user.is_email_verified = True
        request.user.save(update_fields=["is_email_verified"])
        verification.delete()
        messages.success(request, "Your email address has been verified.")
        return redirect("discovery:feed")


signup = SignupView.as_view()


class SportConnectLoginView(LoginView):
    form_class = SportConnectAuthenticationForm

    def get_success_url(self):
        if self.request.user.onboarding_completed_at is None:
            return reverse("accounts:onboarding")
        return super().get_success_url()

    def form_valid(self, form):
        response = super().form_valid(form)
        if form.cleaned_data.get("remember_me"):
            self.request.session.set_expiry(60 * 60 * 24 * 14)
        else:
            self.request.session.set_expiry(0)
        return response


ONBOARDING_SESSION_KEY = "onboarding_data"


@login_required
def onboarding(request):
    """Three-step onboarding wizard: profile basics, interests & sport, done."""
    user = request.user
    if user.onboarding_completed_at is not None:
        return redirect("discovery:feed")

    step = request.session.get("onboarding_step", 1)
    data = request.session.get(ONBOARDING_SESSION_KEY, {})

    if request.method == "POST":
        action = request.POST.get("action", "")
        if action == "back":
            step = max(1, step - 1)
            request.session["onboarding_step"] = step
            return redirect("accounts:onboarding")
        if step == 3:
            complete_onboarding(user, data)
            request.session.pop(ONBOARDING_SESSION_KEY, None)
            request.session.pop("onboarding_step", None)
            messages.success(request, "Your profile is ready — welcome aboard!")
            return redirect("discovery:feed")

        form_class = OnboardingProfileForm if step == 1 else OnboardingInterestsForm
        form = form_class(request.POST)
        if form.is_valid():
            cleaned = form.cleaned_data
            if step == 1:
                data.update(
                    {
                        "first_name": cleaned["first_name"],
                        "last_name": cleaned["last_name"],
                        "bio": cleaned["bio"],
                        "gender": cleaned["gender"],
                        "birth_date": cleaned["birth_date"],
                        "location": cleaned["location"],
                        "suburb": cleaned["suburb"].pk if cleaned["suburb"] else None,
                    }
                )
            else:
                data["interests"] = [i.pk for i in cleaned["interests"]]
                data["sport"] = cleaned["sport"].pk if cleaned["sport"] else None
            request.session[ONBOARDING_SESSION_KEY] = data
            request.session["onboarding_step"] = step + 1
            return redirect("accounts:onboarding")
    else:
        if step == 1:
            initial = {
                "first_name": user.first_name,
                "last_name": user.last_name,
                "bio": getattr(user.profile, "bio", ""),
                "gender": getattr(user.profile, "gender", ""),
                "birth_date": getattr(user.profile, "birth_date", None),
                "location": getattr(user.profile, "location", ""),
                "suburb": getattr(user.profile, "suburb_id", None),
            }
            initial.update(
                {k: v for k, v in data.items() if k in initial}
            )
            form = OnboardingProfileForm(initial=initial)
        elif step == 2:
            from taxonomy.models import Interest

            if "interests" in data:
                interests_initial = Interest.objects.filter(
                    pk__in=data["interests"]
                )
            else:
                interests_initial = Interest.objects.filter(
                    user_interests__user=user,
                    user_interests__sport__isnull=True,
                )
            if "sport" in data:
                sport_initial = data["sport"]
            else:
                sport_initial = getattr(
                    getattr(user.profile, "athlete_profile", None),
                    "sport_id",
                    None,
                )
            form = OnboardingInterestsForm(
                initial={
                    "interests": interests_initial,
                    "sport": sport_initial,
                }
            )
        else:
            form = None

    review = None
    if step == 3:
        from taxonomy.models import Interest, Sport

        review = {
            "first_name": data.get("first_name", ""),
            "last_name": data.get("last_name", ""),
            "location": data.get("location", ""),
            "interests": list(
                Interest.objects.filter(pk__in=data.get("interests", []))
            ),
            "sport": (
                Sport.objects.filter(pk=data.get("sport")).first()
                if data.get("sport")
                else None
            ),
        }

    return render(
        request,
        "registration/onboarding.html",
        {"form": form, "step": step, "data": data, "review": review},
    )


class AccountLockedView(TemplateView):
    template_name = "registration/account_locked.html"


class AccountDeletedView(TemplateView):
    template_name = "registration/account_deleted.html"


login = SportConnectLoginView.as_view()
account_locked = AccountLockedView.as_view()
account_deleted = AccountDeletedView.as_view()
email_verification_confirm = EmailVerificationConfirmView.as_view()

class StaffRequiredMixin:
    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_staff:
            from django.core.exceptions import PermissionDenied
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)


class UserListView(StaffRequiredMixin, ListView):
    model = User
    template_name = "accounts/user_list.html"
    context_object_name = "user_list"
    paginate_by = 50

    def get_queryset(self):
        qs = super().get_queryset()
        q = self.request.GET.get("q", "").strip()
        if q:
            from django.db.models import Q
            qs = qs.filter(
                Q(username__icontains=q)
                | Q(email__icontains=q)
                | Q(first_name__icontains=q)
                | Q(last_name__icontains=q)
            )
        return qs


class UserDetailView(StaffRequiredMixin, DetailView):
    model = User
    template_name = "accounts/user_detail.html"
    context_object_name = "user"


class UserUpdateView(StaffRequiredMixin, UpdateView):
    model = User
    form_class = UserChangeForm
    template_name = "accounts/user_form.html"
    context_object_name = "user"
    success_url = reverse_lazy("accounts:user_list")


class UserDeleteView(StaffRequiredMixin, DeleteView):
    model = User
    template_name = "accounts/user_confirm_delete.html"
    context_object_name = "user"
    success_url = reverse_lazy("accounts:user_list")


user_list = UserListView.as_view()
user_detail = UserDetailView.as_view()
user_update = UserUpdateView.as_view()
user_delete = UserDeleteView.as_view()
