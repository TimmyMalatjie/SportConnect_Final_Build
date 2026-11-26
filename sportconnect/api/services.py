import hashlib
import hmac
import ipaddress
import json
import secrets
import socket
import uuid
from datetime import timedelta
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from django.core.exceptions import ValidationError
from django.utils import timezone

from .models import ApiKey, ApiUsageLog, WebhookDelivery, WebhookEndpoint


def create_api_key(owner, name, scopes=None):
    raw = secrets.token_urlsafe(32)
    key = ApiKey.objects.create(
        owner=owner,
        name=name,
        key_prefix=raw[:8],
        key_hash=hashlib.sha256(raw.encode()).hexdigest(),
        scopes=scopes or ["read"],
    )
    key.raw_key = raw
    return key


def validate_webhook_url(url):
    """Reject webhook URLs that could reach internal/private networks (SSRF)."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValidationError("Webhook URL must use http or https.")
    host = parsed.hostname
    if not host:
        raise ValidationError("Webhook URL is missing a host.")
    try:
        infos = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80))
    except socket.gaierror as exc:
        raise ValidationError("Webhook URL host could not be resolved.") from exc
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            raise ValidationError("Webhook URL must not point to a private or internal address.")
    return url


def create_webhook_endpoint(owner, url, description="", subscribed_events=None, secret=""):
    validate_webhook_url(url)
    return WebhookEndpoint.objects.create(
        owner=owner,
        url=url,
        description=description,
        subscribed_events=subscribed_events or [],
        secret=secret or secrets.token_hex(16),
        is_active=True,
    )


def queue_webhook_event(event_type, payload, owner=None):
    qs = WebhookEndpoint.objects.filter(is_active=True)
    if owner is not None:
        qs = qs.filter(owner=owner)
    deliveries = []
    for endpoint in qs:
        events = endpoint.subscribed_events or []
        if events and event_type not in events:
            continue
        deliveries.append(WebhookDelivery.objects.create(endpoint=endpoint, event_type=event_type, payload=payload))
    return deliveries


def deliver_webhook(delivery):
    body = json.dumps({"event": delivery.event_type, "payload": delivery.payload}, default=str).encode("utf-8")
    headers = {"Content-Type": "application/json", "X-SportConnect-Event": delivery.event_type}
    if delivery.endpoint.secret:
        sig = hmac.new(delivery.endpoint.secret.encode(), body, hashlib.sha256).hexdigest()
        headers["X-SportConnect-Signature"] = sig
    req = Request(delivery.endpoint.url, data=body, headers=headers, method="POST")
    delivery.attempts += 1
    try:
        validate_webhook_url(delivery.endpoint.url)
    except ValidationError as exc:
        delivery.status = WebhookDelivery.Status.FAILED
        delivery.last_error = str(exc)[:1000]
        delivery.save()
        return delivery
    try:
        with urlopen(req, timeout=5) as resp:
            delivery.response_status = getattr(resp, "status", 200)
            delivery.status = WebhookDelivery.Status.DELIVERED
            delivery.delivered_at = timezone.now()
            delivery.next_retry_at = None
            delivery.last_error = ""
    except Exception as exc:
        delivery.response_status = None
        if delivery.attempts < delivery.max_attempts:
            # exponential backoff: 1m, 2m, 4m, 8m, ...
            delay = timedelta(minutes=2 ** (delivery.attempts - 1))
            delivery.status = WebhookDelivery.Status.PENDING
            delivery.next_retry_at = timezone.now() + delay
            delivery.last_error = str(exc)[:1000]
        else:
            delivery.status = WebhookDelivery.Status.FAILED
            delivery.next_retry_at = None
            delivery.last_error = str(exc)[:1000]
    delivery.save()
    return delivery


def process_pending_webhooks(limit=50):
    now = timezone.now()
    qs = (
        WebhookDelivery.objects.filter(status=WebhookDelivery.Status.PENDING)
        .filter(models_q_next_retry(now))
        .select_related("endpoint")[:limit]
    )
    count = 0
    for delivery in qs:
        deliver_webhook(delivery)
        count += 1
    return count


def models_q_next_retry(now):
    from django.db.models import Q

    return Q(next_retry_at__isnull=True) | Q(next_retry_at__lte=now)


def cleanup_api_data(days=90):
    """Delete API usage logs and completed webhook deliveries older than `days`."""
    cutoff = timezone.now() - timedelta(days=days)
    logs_deleted, _ = ApiUsageLog.objects.filter(created_at__lt=cutoff).delete()
    deliveries_deleted, _ = WebhookDelivery.objects.filter(
        created_at__lt=cutoff,
        status__in=[
            WebhookDelivery.Status.DELIVERED,
            WebhookDelivery.Status.FAILED,
        ],
    ).delete()
    return {"usage_logs_deleted": logs_deleted, "deliveries_deleted": deliveries_deleted}
