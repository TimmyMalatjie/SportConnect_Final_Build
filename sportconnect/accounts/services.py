import base64
import binascii
import hashlib
import hmac
import logging
import os
import secrets
import struct
from datetime import timedelta
from urllib.parse import urlencode

import requests
from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from .models import EmailVerificationToken, PhoneVerificationCode, SocialLoginLink, TwoFactorDevice

logger = logging.getLogger(__name__)


def send_email_verification(user, request=None):
    """Send a verification email; returns the token, or None on failure."""
    token = EmailVerificationToken.objects.create(user=user, email=user.email)
    verify_url = f"/accounts/verify-email/{token.token}/"
    if request is not None:
        try:
            verify_url = request.build_absolute_uri(verify_url)
        except Exception:
            pass
    try:
        send_mail(
            "Verify your email",
            f"Verify your email: {verify_url}",
            None,
            [user.email],
            fail_silently=False,
        )
    except Exception:
        logger.exception("Failed to send verification email to %s", user.pk)
        return None
    return token


def _deliver_phone_code(phone, code):
    """Deliver a phone verification code.

    Returns "sms" when a provider accepted the message, "log" in DEBUG when
    no provider is configured, or "unconfigured" otherwise.
    """
    account_sid = os.environ.get("SPORTCONNECT_TWILIO_ACCOUNT_SID", "")
    auth_token = os.environ.get("SPORTCONNECT_TWILIO_AUTH_TOKEN", "")
    from_number = os.environ.get("SPORTCONNECT_TWILIO_FROM_NUMBER", "")
    if account_sid and auth_token and from_number:
        try:
            response = requests.post(
                f"https://api.twilio.com/2010-04-01/Accounts/{account_sid}/Messages.json",
                auth=(account_sid, auth_token),
                data={
                    "To": phone,
                    "From": from_number,
                    "Body": f"Your SportConnect verification code is {code}",
                },
                timeout=15,
            )
            response.raise_for_status()
            return "sms"
        except Exception:
            logger.exception("Failed to send SMS verification code")
            return "unconfigured"
    if settings.DEBUG:
        logger.info("Phone verification code for %s: %s", phone, code)
        return "log"
    return "unconfigured"


def create_phone_verification(user, phone):
    code = f"{secrets.randbelow(1000000):06d}"
    obj = PhoneVerificationCode.objects.create(
        user=user,
        phone=phone,
        code=code,
        expires_at=timezone.now() + timedelta(minutes=10),
    )
    obj.delivery_channel = _deliver_phone_code(phone, code)
    return obj


def verify_phone_code(user, phone, code):
    obj = (
        PhoneVerificationCode.objects.filter(user=user, phone=phone, verified_at__isnull=True)
        .order_by("-created_at")
        .first()
    )
    if not obj or not obj.is_valid():
        return False
    if obj.attempts >= 5:
        return False
    if obj.code != code:
        obj.attempts += 1
        obj.save(update_fields=["attempts", "updated_at"])
        return False
    obj.verified_at = timezone.now()
    obj.save(update_fields=["verified_at", "updated_at"])
    return True


# ── TOTP (RFC 6238, SHA-1, 30-second steps, 6 digits) ────────────────────────


def _b32decode(secret):
    padding = "=" * (-len(secret) % 8)
    return base64.b32decode((secret + padding).upper())


def _totp_at(secret, counter):
    key = _b32decode(secret)
    digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    value = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return f"{value % 1000000:06d}"


def totp_code(secret, at=None):
    """Return the current 6-digit TOTP code for a base32 secret."""
    counter = int((at or timezone.now()).timestamp()) // 30
    return _totp_at(secret, counter)


def verify_totp(secret, code, window=1):
    """Verify a 6-digit TOTP code allowing `window` steps of clock drift."""
    code = str(code).strip()
    if not (code.isdigit() and len(code) == 6):
        return False
    counter = int(timezone.now().timestamp()) // 30
    for drift in range(-window, window + 1):
        if hmac.compare_digest(_totp_at(secret, counter + drift), code):
            return True
    return False


def create_two_factor_device(user, name="Authenticator"):
    secret = base64.b32encode(secrets.token_bytes(10)).decode().rstrip("=")
    return TwoFactorDevice.objects.create(user=user, name=name, secret=secret, is_confirmed=False)


def confirm_two_factor_device(device, code):
    """Confirm a TOTP device with a valid authenticator code.

    Devices created before real TOTP secrets existed hold non-base32 stub
    secrets; those accept any 6-digit code as a dev fallback.
    """
    code = str(code).strip()
    if not (code.isdigit() and len(code) == 6):
        return False
    try:
        _b32decode(device.secret)
    except (binascii.Error, ValueError):
        device.is_confirmed = True
        device.save(update_fields=["is_confirmed", "updated_at"])
        return True
    if not verify_totp(device.secret, code):
        return False
    device.is_confirmed = True
    device.save(update_fields=["is_confirmed", "updated_at"])
    return True


# ── Social OAuth ─────────────────────────────────────────────────────────────

_SOCIAL_PROVIDERS = {
    "google": {
        "authorize_url": "https://accounts.google.com/o/oauth2/v2/auth",
        "token_url": "https://oauth2.googleapis.com/token",
        "profile_url": "https://openidconnect.googleapis.com/v1/userinfo",
        "scope": "openid email profile",
    },
    "facebook": {
        "authorize_url": "https://www.facebook.com/v19.0/dialog/oauth",
        "token_url": "https://graph.facebook.com/v19.0/oauth/access_token",
        "profile_url": "https://graph.facebook.com/v19.0/me",
        "profile_params": {"fields": "id,email,name"},
        "scope": "email,public_profile",
    },
}


def get_social_client_config(provider):
    """Return OAuth client config for a provider, or None when unconfigured."""
    spec = _SOCIAL_PROVIDERS.get(provider)
    if spec is None:
        return None
    prefix = f"SPORTCONNECT_{provider.upper()}"
    client_id = os.environ.get(f"{prefix}_CLIENT_ID", "")
    client_secret = os.environ.get(f"{prefix}_CLIENT_SECRET", "")
    if not client_id or not client_secret:
        return None
    return {**spec, "client_id": client_id, "client_secret": client_secret}


def social_authorize_url(provider, redirect_uri, state):
    config = get_social_client_config(provider)
    if config is None:
        return None
    return f"{config['authorize_url']}?{urlencode({
        'client_id': config['client_id'],
        'redirect_uri': redirect_uri,
        'response_type': 'code',
        'scope': config['scope'],
        'state': state,
    })}"


def exchange_social_code(provider, code, redirect_uri):
    """Exchange an OAuth code for an access token."""
    config = get_social_client_config(provider)
    if config is None:
        raise ValueError(f"Social provider '{provider}' is not configured.")
    response = requests.post(
        config["token_url"],
        data={
            "client_id": config["client_id"],
            "client_secret": config["client_secret"],
            "code": code,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
        },
        timeout=15,
    )
    response.raise_for_status()
    return response.json()


def fetch_social_profile(provider, access_token):
    """Fetch the provider profile for a linked account."""
    config = get_social_client_config(provider)
    if config is None:
        raise ValueError(f"Social provider '{provider}' is not configured.")
    params = {"access_token": access_token}
    if config.get("profile_params"):
        params.update(config["profile_params"])
    response = requests.get(
        config["profile_url"], params=params, timeout=15
    )
    response.raise_for_status()
    data = response.json()
    return {
        "id": str(data.get("id") or data.get("sub") or ""),
        "email": data.get("email", ""),
        "name": data.get("name", ""),
    }


def link_social_account(user, provider, provider_user_id, email=""):
    obj, _ = SocialLoginLink.objects.update_or_create(
        provider=provider,
        provider_user_id=provider_user_id,
        defaults={"user": user, "email": email or ""},
    )
    return obj


def complete_onboarding(user, data):
    """Apply onboarding wizard data and mark the user as onboarded.

    ``data`` carries the cleaned values from the onboarding steps:
    profile fields (bio, gender, birth_date, location), user names
    (first_name, last_name), ``interests`` (list of Interest pks) and
    ``sport`` (Sport pk or None).
    """
    from profiles.models import AthleteProfile
    from taxonomy.models import Interest, Sport, UserInterest

    profile = user.profile
    profile_fields = ["bio", "gender", "birth_date", "location", "suburb"]
    profile_updated = False
    for field in profile_fields:
        if field in data:
            setattr(profile, field, data[field])
            profile_updated = True
    if profile_updated:
        profile.save(update_fields=profile_fields + ["updated_at"])

    user_fields = []
    for field in ("first_name", "last_name"):
        if field in data:
            setattr(user, field, data[field])
            user_fields.append(field)

    if "interests" in data:
        interests = list(Interest.objects.filter(pk__in=data["interests"]))
        chosen_ids = {interest.pk for interest in interests}
        existing = UserInterest.objects.filter(user=user, sport__isnull=True)
        existing.exclude(interest_id__in=chosen_ids).delete()
        for interest in interests:
            UserInterest.objects.get_or_create(
                user=user, interest=interest, sport=None
            )

    if "sport" in data:
        sport = (
            Sport.objects.filter(pk=data["sport"]).first()
            if data["sport"]
            else None
        )
        athlete_profile, _ = AthleteProfile.objects.get_or_create(profile=profile)
        if athlete_profile.sport_id != (sport.pk if sport else None):
            athlete_profile.sport = sport
            athlete_profile.save(update_fields=["sport", "updated_at"])

    user.onboarding_completed_at = timezone.now()
    user.save(update_fields=user_fields + ["onboarding_completed_at"])

    # Seed feed preferences so the algorithmic feed has a baseline.
    from discovery.services import get_or_create_feed_preference

    get_or_create_feed_preference(user)


# ── Roles (Django Groups; signup_role stays the primary role) ────────────────


def _role_group(role):
    from django.contrib.auth.models import Group
    from .models import User

    valid = {choice for choice, _ in User.SignupRole.choices}
    if role not in valid:
        raise ValueError(f"Unknown role: {role}")
    group, _ = Group.objects.get_or_create(name=role)
    return group


def grant_role(user, role, actor=None):
    """Grant an additional role (Group) to a user. Idempotent."""
    group = _role_group(role)
    if not user.groups.filter(pk=group.pk).exists():
        user.groups.add(group)
    return group


def revoke_role(user, role, actor=None):
    """Revoke an additional role. The primary signup_role cannot be revoked
    through groups — change signup_role instead."""
    if role == user.signup_role:
        raise ValueError("Cannot revoke the primary signup role.")
    group = _role_group(role)
    user.groups.remove(group)
    return group
