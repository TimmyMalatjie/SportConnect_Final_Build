import logging

import requests
from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.utils import timezone

from .models import DeviceToken, Notification, NotificationDelivery, NotificationDigest

logger = logging.getLogger("sportconnect.notifications")


def _expo_push_messages(user, notification):
    """Build Expo push messages for a user's active device tokens."""
    tokens = DeviceToken.objects.filter(user=user, is_active=True).values_list(
        "token", flat=True
    )
    return [
        {
            "to": token,
            "title": notification.title,
            "body": notification.body or notification.title,
            "data": {"url": notification.url, "id": str(notification.public_id)},
            "sound": "default",
        }
        for token in tokens
    ]


def send_expo_push(user, notification):
    """Send a notification to the user's devices via the Expo push API.

    Returns True when at least one ticket was accepted, False when push is
    disabled or the user has no device tokens.
    """
    provider = getattr(settings, "PUSH_PROVIDER", "")
    if provider != "expo":
        return False
    messages = _expo_push_messages(user, notification)
    if not messages:
        return False
    headers = {}
    access_token = getattr(settings, "EXPO_ACCESS_TOKEN", "")
    if access_token:
        headers["Authorization"] = f"Bearer {access_token}"
    try:
        response = requests.post(
            "https://exp.host/--/api/v2/push/send",
            json=messages,
            headers=headers,
            timeout=15,
        )
        response.raise_for_status()
        tickets = response.json().get("data", [])
        return any(t.get("status") == "ok" for t in tickets)
    except Exception:  # noqa: BLE001 - delivery failure is recorded by caller
        logger.exception("expo push failed for notification %s", notification.pk)
        return False


def _fcm_push_messages(recipient, notification):
    tokens = list(
        DeviceToken.objects.filter(
            user=recipient, is_active=True, platform__in=["ios", "android"]
        ).values_list("token", flat=True)
    )
    return [
        {
            "token": token,
            "notification": {
                "title": notification.title,
                "body": notification.body or "",
            },
            "data": {
                "url": notification.url or "",
                "kind": notification.kind,
            },
        }
        for token in tokens
    ]


_FCM_TOKEN_CACHE_KEY = "sc:fcm:access_token"


def _fcm_service_account():
    """Load the FCM service-account JSON from FCM_SERVICE_ACCOUNT_FILE."""
    import json
    import os

    path = getattr(settings, "FCM_SERVICE_ACCOUNT_FILE", "") or ""
    if not path or not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        logger.exception("could not read FCM service account file")
        return None


def _rs256_jwt(claims, private_key_pem):
    """Sign claims as an RS256 JWT using the service-account private key."""
    import base64
    import json
    import time as _time

    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding

    def b64(data: bytes) -> str:
        return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")

    header = b64(json.dumps({"alg": "RS256", "typ": "JWT"}).encode())
    body = b64(json.dumps(claims).encode())
    signing_input = f"{header}.{body}".encode()
    key = serialization.load_pem_private_key(
        private_key_pem.encode(), password=None
    )
    signature = key.sign(signing_input, padding.PKCS1v15(), hashes.SHA256())
    return f"{header}.{body}.{b64(signature)}"


def _fcm_access_token():
    """Return a valid FCM OAuth2 access token.

    Priority: static FCM_ACCESS_TOKEN env (manual override) → cached
    service-account token → freshly minted token via the JWT-bearer flow.
    """
    static_token = getattr(settings, "FCM_ACCESS_TOKEN", "") or ""
    if static_token:
        return static_token
    sa = _fcm_service_account()
    if sa is None:
        return ""
    from django.core.cache import cache

    cached = cache.get(_FCM_TOKEN_CACHE_KEY)
    if cached:
        return cached
    import time as _time

    now = int(_time.time())
    claims = {
        "iss": sa.get("client_email"),
        "scope": "https://www.googleapis.com/auth/firebase.messaging",
        "aud": "https://oauth2.googleapis.com/token",
        "iat": now,
        "exp": now + 3600,
    }
    assertion = _rs256_jwt(claims, sa.get("private_key", ""))
    try:
        resp = requests.post(
            "https://oauth2.googleapis.com/token",
            data={
                "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                "assertion": assertion,
            },
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()
    except Exception:
        logger.exception("FCM service-account token exchange failed")
        return ""
    token = data.get("access_token", "")
    expires_in = int(data.get("expires_in", 3600))
    if token:
        cache.set(_FCM_TOKEN_CACHE_KEY, token, max(expires_in - 300, 60))
    return token


def send_fcm_push(recipient, notification):
    """Send push via FCM HTTP v1.

    Authenticates via FCM_ACCESS_TOKEN or the FCM_SERVICE_ACCOUNT_FILE
    service account. Returns False when unconfigured or the recipient has
    no mobile device tokens.
    """
    project_id = getattr(settings, "FCM_PROJECT_ID", "") or ""
    access_token = _fcm_access_token()
    if not project_id or not access_token:
        return False
    messages = _fcm_push_messages(recipient, notification)
    if not messages:
        return False
    url = f"https://fcm.googleapis.com/v1/projects/{project_id}/messages:send"
    headers = {"Authorization": f"Bearer {access_token}"}
    delivered = False
    for message in messages:
        try:
            resp = requests.post(
                url, json={"message": message}, headers=headers, timeout=15
            )
            if resp.status_code == 200:
                delivered = True
            else:
                logger.warning(
                    "FCM push failed for user %s: %s %s",
                    recipient.pk, resp.status_code, resp.text[:200],
                )
        except Exception:  # noqa: BLE001
            logger.exception("FCM push request failed for user %s", recipient.pk)
    return delivered


def send_push(recipient, notification):
    """Dispatch push delivery to the configured provider."""
    if getattr(settings, "PUSH_PROVIDER", "expo") == "fcm":
        return send_fcm_push(recipient, notification)
    return send_expo_push(recipient, notification)


def _in_quiet_hours(pref):
    """True when the user's quiet hours window currently suppresses email/push."""
    if not pref or not pref.quiet_hours_start or not pref.quiet_hours_end:
        return False
    now = timezone.localtime().time()
    start, end = pref.quiet_hours_start, pref.quiet_hours_end
    if start <= end:
        return start <= now < end
    return now >= start or now < end


def send_notification(recipient, kind, title, body="", actor=None, url="",
                      content_object=None, channels=None):
    """Single entry point for creating notifications."""
    if actor is not None:
        from connections.models import Mute

        if Mute.objects.filter(user=recipient, muted=actor).exists():
            return None
    kwargs = {}
    if content_object is not None:
        kwargs["content_type"] = ContentType.objects.get_for_model(content_object)
        kwargs["object_id"] = content_object.pk
    notification = Notification.objects.create(
        recipient=recipient, actor=actor, kind=kind, title=title,
        body=body, url=url, **kwargs,
    )
    pref = getattr(recipient, "notification_preference", None)
    enabled = set(channels or ["in_app"])
    if pref:
        if not pref.in_app_enabled:
            enabled.discard("in_app")
        if not pref.email_enabled:
            enabled.discard("email")
        if not pref.push_enabled:
            enabled.discard("push")
        if kind in (pref.muted_kinds or []):
            logger.debug("notification kind %s muted for %s", kind, recipient)
            return notification
        if _in_quiet_hours(pref):
            enabled -= {Notification.Channel.EMAIL, Notification.Channel.PUSH}
    for channel in enabled:
        NotificationDelivery.objects.create(notification=notification, channel=channel)
    logger.info("notification %s sent to %s", notification.public_id, recipient)
    return notification


def deliver_pending_deliveries(limit=200):
    """Deliver pending NotificationDelivery rows.

    in_app deliveries are marked sent immediately, email deliveries go
    through Django's email backend, and push deliveries go through the
    configured PUSH_PROVIDER (Expo) or are skipped when disabled.
    """
    from django.core.mail import send_mail
    from django.db.models import Q
    from django.utils import timezone

    now = timezone.now()
    pending = NotificationDelivery.objects.filter(
        status=NotificationDelivery.Status.PENDING,
    ).filter(
        Q(next_retry_at__isnull=True) | Q(next_retry_at__lte=now)
    ).select_related("notification__recipient")[:limit]
    sent = failed = skipped = 0
    for delivery in pending:
        notification = delivery.notification
        recipient = notification.recipient
        if delivery.channel == Notification.Channel.IN_APP:
            delivery.status = NotificationDelivery.Status.SENT
            delivery.sent_at = now
            delivery.save(update_fields=["status", "sent_at", "updated_at"])
            sent += 1
        elif delivery.channel == Notification.Channel.EMAIL:
            try:
                send_mail(
                    notification.title,
                    notification.body or notification.title,
                    None,
                    [recipient.email],
                    fail_silently=False,
                )
                delivery.status = NotificationDelivery.Status.SENT
                delivery.sent_at = now
                delivery.save(update_fields=["status", "sent_at", "updated_at"])
                sent += 1
            except Exception as exc:  # noqa: BLE001 - record and continue
                delivery.attempts += 1
                if delivery.attempts < delivery.max_attempts:
                    from datetime import timedelta
                    delivery.status = NotificationDelivery.Status.PENDING
                    delivery.next_retry_at = now + timedelta(minutes=5 * delivery.attempts)
                    delivery.error = str(exc)
                    delivery.save(update_fields=["status", "attempts", "next_retry_at", "error", "updated_at"])
                    failed += 1
                else:
                    delivery.status = NotificationDelivery.Status.FAILED
                    delivery.error = str(exc)
                    delivery.save(update_fields=["status", "attempts", "error", "updated_at"])
                    failed += 1
                logger.exception(
                    "email delivery failed for %s", notification.public_id
                )
        elif delivery.channel == Notification.Channel.PUSH:
            try:
                if send_push(recipient, notification):
                    delivery.status = NotificationDelivery.Status.SENT
                    delivery.sent_at = now
                    delivery.save(update_fields=["status", "sent_at", "updated_at"])
                    sent += 1
                else:
                    delivery.status = NotificationDelivery.Status.SKIPPED
                    delivery.error = "push disabled or no device tokens"
                    delivery.save(update_fields=["status", "error", "updated_at"])
                    skipped += 1
            except Exception as exc:  # noqa: BLE001
                delivery.attempts += 1
                delivery.error = str(exc)
                if delivery.attempts >= delivery.max_attempts:
                    delivery.status = NotificationDelivery.Status.FAILED
                delivery.save(update_fields=["status", "attempts", "error", "updated_at"])
                failed += 1
    logger.info(
        "deliveries: %s sent, %s failed, %s skipped", sent, failed, skipped
    )
    return {"sent": sent, "failed": failed, "skipped": skipped}


def send_notification_digests():
    """Email each user a periodic digest of their recent notifications.

    Daily digests cover the past 24 hours and are sent at most once per day;
    weekly digests cover the past 7 days and are sent at most once per week.
    Users can opt out or change frequency via NotificationPreference.
    """
    from datetime import timedelta

    from django.contrib.auth import get_user_model
    from django.core.mail import send_mail

    now = timezone.now()
    User = get_user_model()
    user_ids = (
        Notification.objects.filter(created_at__gte=now - timedelta(days=7))
        .values_list("recipient_id", flat=True)
        .distinct()
    )
    digests_sent = 0
    for user in User.objects.filter(pk__in=list(user_ids)):
        pref = getattr(user, "notification_preference", None)
        if pref and (not pref.digest_enabled or not pref.email_enabled):
            continue
        frequency = (
            pref.digest_frequency if pref
            else NotificationDigest.Frequency.DAILY
        )
        days = 7 if frequency == NotificationDigest.Frequency.WEEKLY else 1
        since = now - timedelta(days=days)
        if NotificationDigest.objects.filter(
            user=user, frequency=frequency, sent_at__gte=since
        ).exists():
            continue
        notifications = list(
            Notification.objects.filter(
                recipient=user, created_at__gte=since
            ).order_by("-created_at")[:20]
        )
        if not notifications:
            continue
        lines = "\n".join(f"- {n.title}" for n in notifications)
        try:
            send_mail(
                f"SportConnect digest: {len(notifications)} notification(s)",
                lines,
                None,
                [user.email],
                fail_silently=False,
            )
        except Exception:  # noqa: BLE001
            logger.exception("digest email failed for user %s", user.pk)
            continue
        NotificationDigest.objects.create(
            user=user,
            frequency=frequency,
            period_start=since,
            period_end=now,
            notification_count=len(notifications),
            sent_at=now,
        )
        digests_sent += 1
    logger.info("sent %s notification digests", digests_sent)
    return digests_sent
