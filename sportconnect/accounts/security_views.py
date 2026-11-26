from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from .forms_extra import (
    PhoneVerificationConfirmForm,
    PhoneVerificationRequestForm,
    TwoFactorConfirmForm,
    TwoFactorSetupForm,
)
from .models import SocialLoginLink, TwoFactorDevice
from .services import (
    confirm_two_factor_device,
    create_phone_verification,
    create_two_factor_device,
    exchange_social_code,
    fetch_social_profile,
    link_social_account,
    send_email_verification,
    social_authorize_url,
    verify_phone_code,
)


@login_required
def email_verification_send(request):
    if request.method == "POST":
        token = send_email_verification(request.user, request=request)
        if token is None:
            messages.error(request, "Could not send the verification email. Please try again later.")
        else:
            messages.success(request, "Verification email sent.")
    return redirect("accounts:account_security")


@login_required
def phone_verification_request(request):
    if request.method == "POST":
        form = PhoneVerificationRequestForm(request.POST)
        if form.is_valid():
            verification = create_phone_verification(
                request.user, form.cleaned_data["phone"]
            )
            channel = getattr(verification, "delivery_channel", "unconfigured")
            if channel == "sms":
                messages.success(request, "Verification code sent.")
            elif channel == "log":
                messages.info(
                    request,
                    "Debug mode: the verification code was written to the server log.",
                )
            else:
                messages.error(
                    request,
                    "SMS delivery is not configured; the code cannot be sent.",
                )
                return redirect("accounts:account_security")
            return redirect("accounts:phone_verification_confirm")
    else:
        form = PhoneVerificationRequestForm()
    return render(request, "registration/phone_verify_request.html", {"form": form})


@login_required
def phone_verification_confirm(request):
    if request.method == "POST":
        form = PhoneVerificationConfirmForm(request.POST)
        if form.is_valid():
            ok = verify_phone_code(request.user, form.cleaned_data["phone"], form.cleaned_data["code"])
            if ok:
                messages.success(request, "Phone number verified.")
                return redirect("accounts:account_security")
            messages.error(request, "Invalid or expired code.")
    else:
        form = PhoneVerificationConfirmForm()
    return render(request, "registration/phone_verify_confirm.html", {"form": form})


@login_required
def two_factor_setup(request):
    if request.method == "POST":
        form = TwoFactorSetupForm(request.POST)
        if form.is_valid():
            device = create_two_factor_device(request.user, name=form.cleaned_data["name"])
            return redirect("accounts:two_factor_confirm", pk=device.pk)
    else:
        form = TwoFactorSetupForm()
    return render(request, "registration/two_factor_setup.html", {"form": form})


@login_required
def two_factor_confirm(request, pk):
    device = get_object_or_404(TwoFactorDevice, pk=pk, user=request.user)
    if request.method == "POST":
        form = TwoFactorConfirmForm(request.POST)
        if form.is_valid():
            if confirm_two_factor_device(device, form.cleaned_data["code"]):
                messages.success(request, "Two-factor device confirmed.")
                return redirect("accounts:account_security")
            messages.error(request, "Invalid code.")
    else:
        form = TwoFactorConfirmForm()
    return render(request, "registration/two_factor_confirm.html", {"form": form, "device": device})


@login_required
def account_security(request):
    devices = request.user.two_factor_devices.all()
    social_links = request.user.social_login_links.all()
    return render(request, "registration/account_security.html", {"devices": devices, "social_links": social_links})


@login_required
def account_settings(request):
    return render(request, "accounts/settings.html")


@login_required
def social_login_start(request, provider):
    """Begin a real OAuth link flow for a configured social provider."""
    import secrets as _secrets

    state = _secrets.token_urlsafe(16)
    redirect_uri = request.build_absolute_uri(
        f"/accounts/social/{provider}/callback/"
    )
    url = social_authorize_url(provider, redirect_uri, state)
    if url is None:
        messages.error(
            request, f"Social sign-in for {provider} is not configured."
        )
        return redirect("accounts:account_security")
    request.session[f"social_oauth_{provider}"] = {
        "state": state,
        "redirect_uri": redirect_uri,
    }
    return redirect(url)


@login_required
def social_login_callback(request, provider):
    """Complete the OAuth flow and link the verified provider identity."""
    session_state = request.session.pop(f"social_oauth_{provider}", None)
    code = request.GET.get("code", "")
    state = request.GET.get("state", "")
    if not session_state or not code or state != session_state.get("state"):
        messages.error(request, "Social sign-in failed or expired. Please try again.")
        return redirect("accounts:account_security")
    try:
        tokens = exchange_social_code(
            provider, code, session_state["redirect_uri"]
        )
        profile = fetch_social_profile(provider, tokens["access_token"])
    except Exception:
        messages.error(request, f"Could not verify your {provider} account.")
        return redirect("accounts:account_security")
    if not profile["id"]:
        messages.error(request, f"{provider} did not return an account id.")
        return redirect("accounts:account_security")
    existing = SocialLoginLink.objects.filter(
        provider=provider, provider_user_id=profile["id"]
    ).exclude(user=request.user).first()
    if existing is not None:
        messages.error(
            request,
            f"That {provider} account is already linked to another user.",
        )
        return redirect("accounts:account_security")
    link_social_account(
        request.user, provider, profile["id"], email=profile.get("email", "")
    )
    messages.success(request, f"{provider} account linked.")
    return redirect("accounts:account_security")
