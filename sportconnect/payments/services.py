import logging
import uuid
from decimal import Decimal
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Q, Sum
from django.urls import reverse
from django.utils import timezone

logger = logging.getLogger("sportconnect.payments")

from .exceptions import PaymentStateError
from .models import (
    Commission, Invoice, InvoiceLine, Payment, PaymentMethod,
    PaymentWebhookEvent, Payout, PayoutDetail, Refund, Subscription,
    SubscriptionPlan,
)
from .providers import get_payment_provider as _provider


def get_payment_provider(name="stub"):
    return _provider(name)


def _default_provider_name():
    return getattr(settings, "PAYMENT_PROVIDER", "stub") or "stub"


@transaction.atomic
def create_payment(
    *,
    payer,
    amount,
    payee=None,
    purpose=Payment.Purpose.OTHER,
    description="",
    provider_name=None,
):
    amount = Decimal(str(amount))
    provider_name = provider_name or _default_provider_name()
    payment = Payment.objects.create(
        payer=payer,
        payee=payee,
        purpose=purpose,
        status=Payment.Status.PENDING,
        amount=amount,
        description=description,
    )
    provider = get_payment_provider(provider_name)
    provider.create_payment_intent(payment)
    return payment


def create_booking_payment(booking, amount=None, provider_name=None):
    """Create and link a pending payment for a booking."""
    if booking.payment_id:
        return booking.payment
    amount = amount if amount is not None else Decimal("0.00")
    service_owner = getattr(booking.service, "owner", None)
    payment = create_payment(
        payer=booking.owner,
        payee=service_owner,
        amount=amount,
        purpose=Payment.Purpose.BOOKING,
        description=f"Booking: {booking.service}",
        provider_name=provider_name,
    )
    booking.payment = payment
    booking.save(update_fields=["payment", "updated_at"])
    return payment


def create_invoice_payment(invoice, provider_name=None):
    """Create a pending payment for an unpaid invoice."""
    existing = invoice.payments.filter(status=Payment.Status.PENDING).first()
    if existing:
        return existing
    payment = create_payment(
        payer=invoice.billed_to,
        payee=invoice.issued_by,
        amount=invoice.total_amount,
        purpose=Payment.Purpose.INVOICE,
        description=f"Invoice: {invoice}",
        provider_name=provider_name,
    )
    payment.invoice = invoice
    payment.currency_code = invoice.currency_code
    payment.save(update_fields=["invoice", "currency_code", "updated_at"])
    return payment


def capture_payment(payment, provider_reference=""):
    """Mark a pending payment as paid."""
    if payment.status != Payment.Status.PENDING:
        raise PaymentStateError(
            f"Cannot capture payment in status {payment.status}"
        )
    payment.status = Payment.Status.PAID
    payment.paid_at = timezone.now()
    if provider_reference:
        payment.provider_reference = provider_reference
    payment.save()
    fulfill_payment(payment)
    return payment


def create_event_registration_payment(registration, provider_name=None):
    """Create and link a pending payment for a paid event registration."""
    if registration.payment_id:
        return registration.payment
    event = registration.event
    payment = create_payment(
        payer=registration.user,
        payee=event.organizer,
        amount=event.entry_fee,
        purpose=Payment.Purpose.EVENT_REGISTRATION,
        description=f"Event registration: {event.title}",
        provider_name=provider_name,
    )
    registration.payment = payment
    registration.save(update_fields=["payment", "updated_at"])
    return payment


def _sync_invoice_status(invoice):
    """Recompute invoice status from its paid payments."""
    if invoice.status == Invoice.Status.VOID:
        return invoice
    paid_total = invoice.payments.filter(
        status__in=[Payment.Status.PAID, Payment.Status.PARTIALLY_REFUNDED]
    ).aggregate(
        total=Sum("amount")
    )["total"] or Decimal("0")
    invoice_total = Decimal(str(invoice.total_amount))
    if paid_total >= invoice_total:
        invoice.status = Invoice.Status.PAID
    elif paid_total > 0:
        invoice.status = Invoice.Status.PARTIALLY_PAID
    else:
        invoice.status = Invoice.Status.ISSUED
    invoice.save(update_fields=["status", "updated_at"])
    return invoice


def _fulfill_booking_payment(payment):
    booking = payment.bookings.select_related(
        "service__owner", "owner"
    ).first()
    if booking is None:
        return
    from bookings.services import handle_booking_payment_received

    handle_booking_payment_received(booking)


def _fulfill_fundraiser_payment(payment):
    fundraiser = getattr(payment, "challenge_fundraiser", None)
    if fundraiser is None:
        return
    from challenges.services import record_fundraiser_payment_fulfilled

    record_fundraiser_payment_fulfilled(payment)


def _fulfill_donation_payment(payment):
    stream = getattr(payment, "livestream", None)
    if stream is None or payment.payee_id is None:
        return
    from notifications.services import send_notification

    send_notification(
        payment.payee,
        "system",
        f"Donation received: {payment.currency_code} {payment.amount}",
        body=payment.description,
        actor=payment.payer,
        content_object=stream,
    )


def fulfill_payment(payment):
    """Apply side effects after a payment is captured.

    Every purpose has an explicit branch so paid payments cannot silently
    skip business logic. ``fulfilled_at`` makes repeated calls idempotent.
    """
    if payment.status != Payment.Status.PAID or payment.fulfilled_at:
        return payment
    if payment.purpose == Payment.Purpose.SUBSCRIPTION and payment.subscription_plan_id:
        activate_subscription_for_payment(payment)
    elif payment.purpose == Payment.Purpose.SHOP_ORDER:
        from shop.services import mark_order_paid_for_payment

        mark_order_paid_for_payment(payment)
    elif payment.purpose == Payment.Purpose.EVENT_REGISTRATION:
        from events.services import fulfill_event_registration_payment

        fulfill_event_registration_payment(payment)
    elif payment.purpose == Payment.Purpose.INVOICE and payment.invoice_id:
        _sync_invoice_status(payment.invoice)
    elif payment.purpose == Payment.Purpose.BOOKING:
        _fulfill_booking_payment(payment)
    elif payment.purpose == Payment.Purpose.CHALLENGE_FUNDRAISER:
        _fulfill_fundraiser_payment(payment)
    elif payment.purpose == Payment.Purpose.PACKAGE:
        from bookings.services import fulfill_package_purchase

        fulfill_package_purchase(payment)
    elif payment.purpose == Payment.Purpose.DONATION:
        _fulfill_donation_payment(payment)
    # Payment.Purpose.OTHER has no additional side effects.
    _record_commission(payment)
    payment.fulfilled_at = timezone.now()
    payment.save(update_fields=["fulfilled_at", "updated_at"])
    return payment


def _reverse_booking_payment(payment):
    booking = payment.bookings.select_related("service__owner", "owner").first()
    if booking is None:
        return
    from bookings.services import handle_booking_payment_refunded

    handle_booking_payment_refunded(booking)


def _reverse_fundraiser_payment(payment):
    fundraiser = getattr(payment, "challenge_fundraiser", None)
    if fundraiser is None:
        return
    from challenges.services import record_fundraiser_payment_refunded

    record_fundraiser_payment_refunded(payment)


def _reverse_shop_order_payment(payment):
    from shop.services import handle_order_payment_refunded

    handle_order_payment_refunded(payment)


def _reverse_package_payment(payment):
    from bookings.models import PackagePurchase

    for purchase in payment.package_purchases.all():
        if purchase.sessions_remaining:
            purchase.sessions_remaining = 0
            purchase.save(update_fields=["sessions_remaining", "updated_at"])


def _reverse_subscription_payment(payment):
    for subscription in payment.subscriptions.filter(
        status__in=[Subscription.Status.ACTIVE, Subscription.Status.PAST_DUE]
    ):
        subscription.status = Subscription.Status.EXPIRED
        subscription.current_period_end = timezone.now()
        subscription.save(
            update_fields=["status", "current_period_end", "updated_at"]
        )


def _reverse_invoice_payment(payment):
    if payment.invoice_id:
        _sync_invoice_status(payment.invoice)


def reverse_payment_effects(payment):
    """Apply reversal side effects once a payment is fully refunded."""
    if payment.status != Payment.Status.REFUNDED or payment.reversal_processed_at:
        return payment
    if payment.purpose == Payment.Purpose.BOOKING:
        _reverse_booking_payment(payment)
    elif payment.purpose == Payment.Purpose.CHALLENGE_FUNDRAISER:
        _reverse_fundraiser_payment(payment)
    elif payment.purpose == Payment.Purpose.SHOP_ORDER:
        _reverse_shop_order_payment(payment)
    elif payment.purpose == Payment.Purpose.SUBSCRIPTION:
        _reverse_subscription_payment(payment)
    elif payment.purpose == Payment.Purpose.INVOICE:
        _reverse_invoice_payment(payment)
    elif payment.purpose == Payment.Purpose.PACKAGE:
        _reverse_package_payment(payment)
    elif payment.purpose == Payment.Purpose.EVENT_REGISTRATION:
        from events.services import handle_event_registration_payment_refunded

        handle_event_registration_payment_refunded(payment)
    elif payment.purpose == Payment.Purpose.DONATION:
        stream = getattr(payment, "livestream", None)
        if stream is not None and payment.payee_id is not None:
            from notifications.services import send_notification

            send_notification(
                payment.payee,
                "system",
                f"Donation refunded: {payment.currency_code} {payment.amount}",
                body=payment.description,
                actor=payment.payer,
                content_object=stream,
            )
    payment.reversal_processed_at = timezone.now()
    payment.save(update_fields=["reversal_processed_at", "updated_at"])
    return payment


def mark_payment_refunded(payment):
    """Mark a paid payment refunded and run reversal side effects once."""
    if payment.status == Payment.Status.REFUNDED:
        reverse_payment_effects(payment)
        return payment
    if payment.status not in (Payment.Status.PAID, Payment.Status.PARTIALLY_REFUNDED):
        raise PaymentStateError(
            f"Cannot refund payment in status {payment.status}"
        )
    payment.status = Payment.Status.REFUNDED
    payment.save(update_fields=["status", "updated_at"])
    reverse_payment_effects(payment)
    return payment


def _record_commission(payment):
    """Record platform commission on payee payments, once per payment."""
    rate = Decimal(str(getattr(settings, "PLATFORM_COMMISSION_RATE_PERCENT", 0)))
    if rate <= 0 or payment.payee_id is None:
        return
    if payment.commissions.exists():
        return
    gross = payment.amount
    amount = (gross * rate / Decimal("100")).quantize(Decimal("0.01"))
    if amount <= 0:
        return
    Commission.objects.create(
        payment=payment,
        payee=payment.payee,
        gross_amount=gross,
        rate_percent=rate,
        amount=amount,
        currency_code=payment.currency_code,
    )


def create_payout(payee, amount, currency_code="ZAR", period_start=None,
                  period_end=None, notes="", reference=""):
    """Create a pending payout for a payee (manual ledger entry)."""
    return Payout.objects.create(
        payee=payee,
        amount=Decimal(str(amount)),
        currency_code=currency_code,
        period_start=period_start,
        period_end=period_end,
        notes=notes,
        reference=reference,
    )


def generate_weekly_payouts(now=None):
    """Create pending payouts for payees with a positive weekly net balance.

    Net = sum of PAID payments received in the last 7 days minus recorded
    commission, minus payouts already created in the same window (prevents
    double-paying when the task re-runs).
    """
    now = now or timezone.now()
    window_start = now - timedelta(days=7)
    payments = (
        Payment.objects.filter(
            payee__isnull=False,
            status__in=[Payment.Status.PAID, Payment.Status.PARTIALLY_REFUNDED],
            paid_at__gte=window_start,
            paid_at__lte=now,
        )
        .prefetch_related("refunds", "commissions")
        .select_related("payee")
    )
    already_paid_out = {
        row["payee_id"]: row["total"] or Decimal("0")
        for row in Payout.objects.filter(
            created_at__gte=window_start,
            status__in=[Payout.Status.PENDING, Payout.Status.PROCESSING, Payout.Status.PAID],
        )
        .values("payee_id")
        .annotate(total=Sum("amount"))
    }
    net_by_payee = {}
    currency_by_payee = {}
    for payment in payments:
        commission_total = sum(
            (c.amount for c in payment.commissions.all()), Decimal("0")
        )
        refunded_total = sum(
            (
                r.amount
                for r in payment.refunds.all()
                if r.status == Refund.Status.PROCESSED
            ),
            Decimal("0"),
        )
        net = payment.amount - commission_total - refunded_total
        if net <= 0:
            continue
        payee_id = payment.payee_id
        net_by_payee[payee_id] = net_by_payee.get(payee_id, Decimal("0")) + net
        currency_by_payee[payee_id] = payment.currency_code
    created = []
    for payee_id, gross_net in net_by_payee.items():
        net = gross_net - already_paid_out.get(payee_id, Decimal("0"))
        if net <= 0:
            continue
        from django.contrib.auth import get_user_model
        payee = get_user_model().objects.get(pk=payee_id)
        payout = create_payout(
            payee,
            net,
            currency_code=currency_by_payee.get(payee_id, "ZAR"),
            period_start=window_start.date(),
            period_end=now.date(),
            notes="Weekly automated payout",
            reference=f"weekly-{now.date().isoformat()}-{payee_id}",
        )
        try:
            from notifications.services import send_notification
            send_notification(
                payee,
                "system",
                "Payout created",
                f"A payout of {payout.currency_code} {payout.amount} is pending.",
                url=reverse("payments:payout_list"),
                content_object=payout,
            )
        except Exception:
            logger.exception("payout notification failed for %s", payee_id)
        created.append(payout)
    return created


def mark_payout_paid(payout, processed_by):
    """Mark a pending/processing payout as paid."""
    if payout.status not in (Payout.Status.PENDING, Payout.Status.PROCESSING):
        raise PaymentStateError(
            f"Cannot pay out payout in status {payout.status}"
        )
    payout.status = Payout.Status.PAID
    payout.paid_at = timezone.now()
    payout.paid_by = processed_by
    payout.save(update_fields=["status", "paid_at", "paid_by", "updated_at"])
    return payout


def activate_subscription_for_payment(payment):
    plan = payment.subscription_plan
    now = timezone.now()
    days = 365 if plan.billing_period == "yearly" else 30
    period_end = now + timedelta(days=days)
    subscription = Subscription.objects.filter(
        subscriber=payment.payer, plan=plan,
        status__in=[Subscription.Status.ACTIVE, Subscription.Status.PAST_DUE],
    ).order_by("-current_period_end").first()
    if subscription and subscription.current_period_end and subscription.current_period_end > now:
        subscription.current_period_end = subscription.current_period_end + timedelta(days=days)
        subscription.status = Subscription.Status.ACTIVE
        subscription.payment = payment
        subscription.save(update_fields=["current_period_end", "status", "payment", "updated_at"])
    elif subscription:
        subscription.current_period_start = now
        subscription.current_period_end = period_end
        subscription.status = Subscription.Status.ACTIVE
        subscription.cancelled_at = None
        subscription.payment = payment
        subscription.save()
    else:
        Subscription.objects.create(
            subscriber=payment.payer,
            plan=plan,
            status=Subscription.Status.ACTIVE,
            current_period_start=now,
            current_period_end=period_end,
            payment=payment,
        )
    return subscription


def subscribe_user(user, plan, provider_name=None):
    """Create a pending subscription payment for a plan."""
    provider_name = provider_name or getattr(settings, "PAYMENT_PROVIDER", "stub")
    payment = create_payment(
        payer=user,
        amount=plan.price_amount,
        purpose=Payment.Purpose.SUBSCRIPTION,
        description=f"{plan.name} subscription ({plan.billing_period})",
        provider_name=provider_name,
    )
    payment.subscription_plan = plan
    payment.save(update_fields=["subscription_plan", "updated_at"])
    return payment


def user_has_active_subscription(user):
    if not user or not getattr(user, "is_authenticated", False):
        return False
    return Subscription.objects.filter(
        subscriber=user,
        status__in=[Subscription.Status.ACTIVE, Subscription.Status.PAST_DUE],
    ).filter(
        Q(current_period_end__isnull=True) | Q(current_period_end__gt=timezone.now())
    ).exists()


def fail_payment(payment, reason=""):
    if payment.status != Payment.Status.PENDING:
        raise PaymentStateError(
            f"Cannot fail payment in status {payment.status}"
        )
    payment.status = Payment.Status.FAILED
    payment.failure_reason = reason
    payment.save()
    if payment.purpose == Payment.Purpose.BOOKING:
        booking = payment.bookings.select_related("service__owner", "owner").first()
        if booking is not None:
            from bookings.services import handle_booking_payment_failed

            handle_booking_payment_failed(booking, reason=reason)
    elif payment.purpose == Payment.Purpose.SHOP_ORDER:
        from shop.services import handle_order_payment_failed

        handle_order_payment_failed(payment)
    return payment


def _refund_total(payment, statuses):
    from django.db.models import Sum

    total = payment.refunds.filter(status__in=statuses).aggregate(
        total=Sum("amount")
    )["total"]
    return total or Decimal("0")


def request_refund(payment, requested_by, amount=None, reason=""):
    """Create a refund request, capped at the unrefunded portion of a paid payment."""
    if payment.status not in (Payment.Status.PAID, Payment.Status.PARTIALLY_REFUNDED):
        raise PaymentStateError("Only paid payments can be refunded.")
    amount = Decimal(str(amount if amount is not None else payment.amount))
    if amount <= 0:
        raise PaymentStateError("Refund amount must be positive.")
    committed = _refund_total(
        payment, [Refund.Status.PENDING, Refund.Status.PROCESSED]
    )
    remaining = payment.amount - committed
    if amount > remaining:
        raise PaymentStateError(
            f"Refund amount exceeds the refundable balance ({remaining} {payment.currency_code})."
        )
    return Refund.objects.create(
        payment=payment,
        requested_by=requested_by,
        amount=amount,
        currency_code=payment.currency_code,
        reason=reason,
    )


def process_refund(refund):
    """Complete a pending refund; payment is marked refunded only when fully refunded."""
    if refund.status != Refund.Status.PENDING:
        raise PaymentStateError(
            f"Cannot process refund in status {refund.status}"
        )
    refund.status = Refund.Status.PROCESSED
    refund.processed_at = timezone.now()
    refund.save()
    payment = refund.payment
    refunded_total = _refund_total(payment, [Refund.Status.PROCESSED])
    new_status = (
        Payment.Status.REFUNDED
        if refunded_total >= payment.amount
        else Payment.Status.PARTIALLY_REFUNDED
    )
    payment.status = new_status
    payment.save(update_fields=["status", "updated_at"])
    if new_status == Payment.Status.REFUNDED:
        reverse_payment_effects(payment)
    return refund


def expire_subscriptions(now=None):
    """Mark subscriptions whose paid period has ended as expired."""
    now = now or timezone.now()
    return Subscription.objects.filter(
        status__in=[Subscription.Status.ACTIVE, Subscription.Status.PAST_DUE],
        current_period_end__lt=now,
    ).update(status=Subscription.Status.EXPIRED)


def record_webhook_event(provider, event_type, payload, payment=None):
    payload = payload or {}
    dedupe_key = (
        payload.get("pf_payment_id")
        or payload.get("m_payment_id")
        or payload.get("provider_reference")
        or payload.get("reference")
        or ""
    )
    event = PaymentWebhookEvent.objects.create(
        provider=provider,
        event_type=event_type,
        dedupe_key=str(dedupe_key)[:200],
        payload=payload,
        payment=payment,
    )
    return event


def process_webhook_event(event):
    if event.processed_at:
        return event
    payload = event.payload or {}
    reference = payload.get("provider_reference") or payload.get("reference")
    payment = event.payment
    if payment is None and reference:
        payment = Payment.objects.filter(provider_reference=reference).first()
        if payment:
            event.payment = payment
    if payment and event.event_type in {"payment.captured", "payment.paid"}:
        if payment.status == Payment.Status.PENDING:
            capture_payment(payment, provider_reference=reference or "")
    elif payment and event.event_type in {"payment.failed"}:
        if payment.status == Payment.Status.PENDING:
            fail_payment(payment, reason=payload.get("reason", ""))
    elif payment and event.event_type in {"payment.refunded"} and payment.status in {
        Payment.Status.PAID, Payment.Status.PARTIALLY_REFUNDED
    }:
        mark_payment_refunded(payment)
    event.processed_at = timezone.now()
    event.save(update_fields=["payment", "processed_at", "updated_at"])
    return event


def deliver_webhook(provider, event_type, payload):
    event = record_webhook_event(provider, event_type, payload)
    return process_webhook_event(event)


# ---------------------------------------------------------------------------
# Saved payment methods / auto-renewal
# ---------------------------------------------------------------------------

@transaction.atomic
def save_payment_method(
    *,
    owner,
    provider,
    provider_token,
    card_brand="",
    card_last4="",
    expiry_month=None,
    expiry_year=None,
    make_default=False,
):
    """Store a tokenized payment method for ``owner``.

    De-duplicates on (owner, provider, token) so checkout callbacks can be
    retried safely. The first method for a user becomes the default.
    """
    import hashlib

    lookup = hashlib.sha256(
        f"{provider}:{provider_token}".encode()
    ).hexdigest()
    existing = PaymentMethod.objects.filter(
        owner=owner, provider=provider, token_lookup=lookup
    ).first()
    if existing is not None:
        if not existing.is_active:
            existing.is_active = True
            existing.save(update_fields=["is_active", "updated_at"])
        if make_default:
            set_default_payment_method(existing)
        return existing

    has_any = PaymentMethod.objects.filter(owner=owner, is_active=True).exists()
    method = PaymentMethod.objects.create(
        owner=owner,
        provider=provider,
        provider_token=provider_token,
        token_lookup=lookup,
        card_brand=card_brand or "",
        card_last4=(card_last4 or "")[:4],
        expiry_month=expiry_month,
        expiry_year=expiry_year,
        is_default=make_default or not has_any,
        is_active=True,
    )
    if method.is_default:
        PaymentMethod.objects.filter(owner=owner).exclude(pk=method.pk).update(
            is_default=False
        )
    return method


def set_default_payment_method(method):
    """Make ``method`` the owner's default, clearing the previous default."""
    if not method.is_active:
        raise PaymentStateError("Cannot set an inactive payment method as default.")
    PaymentMethod.objects.filter(owner=method.owner, is_default=True).exclude(
        pk=method.pk
    ).update(is_default=False)
    method.is_default = True
    method.save(update_fields=["is_default", "updated_at"])
    return method


def remove_payment_method(method):
    """Deactivate a payment method and detach it from subscriptions."""
    method.is_active = False
    method.is_default = False
    method.save(update_fields=["is_active", "is_default", "updated_at"])
    Subscription.objects.filter(payment_method=method).update(
        payment_method=None, auto_renew=False, next_charge_at=None
    )
    return method


def charge_payment_method(method, *, amount, purpose=Payment.Purpose.SUBSCRIPTION,
                          description="", subscription=None):
    """Create a payment and charge it against a saved payment method.

    Returns the Payment. Raises PaymentStateError when the provider cannot
    do merchant-initiated charges or the charge fails.
    """
    if not method.is_active:
        raise PaymentStateError("Payment method is not active.")
    provider = get_payment_provider(method.provider)
    if not getattr(provider, "supports_recurring", False):
        raise PaymentStateError(
            f"Provider '{method.provider}' does not support saved-method charges."
        )
    payment = Payment.objects.create(
        payer=method.owner,
        purpose=purpose,
        status=Payment.Status.PENDING,
        amount=Decimal(str(amount)),
        description=description,
        subscription_plan=(
            subscription.plan if subscription is not None else None
        ),
    )
    try:
        provider.charge_token(method, payment)
    except Exception as exc:  # provider/network failure
        payment.status = Payment.Status.FAILED
        payment.failure_reason = str(exc)[:300]
        payment.save(update_fields=["status", "failure_reason", "updated_at"])
        raise PaymentStateError(f"Charge failed: {exc}") from exc
    return payment


def _subscription_period(subscription, anchor=None):
    """Return (period_start, period_end) for the next billing period."""
    from datetime import timedelta

    anchor = anchor or timezone.now()
    days = 365 if subscription.plan.billing_period == "yearly" else 30
    start = subscription.current_period_end or anchor
    return anchor, start + timedelta(days=days)


def _notify_subscription_charge(subscription, title, body):
    try:
        from notifications.services import send_notification

        send_notification(
            subscription.subscriber,
            "system",
            title,
            body=body,
            content_object=subscription,
        )
    except Exception:
        logger.exception("subscription notification failed for %s", subscription.pk)


def charge_due_subscriptions(now=None):
    """Charge auto-renew subscriptions whose next_charge_at has passed.

    Gated by ``settings.SUBSCRIPTION_AUTO_RENEW`` (off by default until the
    PayFast tokenization rail is verified in sandbox). On failure the
    subscription enters dunning: up to 3 retries over ~7 days, then it is
    marked PAST_DUE and left for ``expire_subscriptions`` to expire at
    period end.
    """
    now = now or timezone.now()
    if not getattr(settings, "SUBSCRIPTION_AUTO_RENEW", False):
        return []
    due = (
        Subscription.objects.filter(
            status__in=[
                Subscription.Status.ACTIVE, Subscription.Status.PAST_DUE
            ],
            auto_renew=True,
            cancelled_at__isnull=True,
            next_charge_at__lte=now,
            payment_method__is_active=True,
        )
        .select_related("plan", "payment_method", "subscriber")
    )
    charged = []
    for subscription in due:
        method = subscription.payment_method
        try:
            payment = charge_payment_method(
                method,
                amount=subscription.plan.price_amount,
                purpose=Payment.Purpose.SUBSCRIPTION,
                description=(
                    f"{subscription.plan.name} subscription "
                    f"({subscription.plan.billing_period}) — auto-renew"
                ),
                subscription=subscription,
            )
        except PaymentStateError as exc:
            _dunning_retry(subscription, now, reason=str(exc))
            continue
        # Payment is captured by the provider; fulfill_payment already ran
        # activate_subscription_for_payment, so reload before scheduling the
        # next charge off the new period end.
        subscription.refresh_from_db()
        subscription.dunning_attempts = 0
        subscription.status = Subscription.Status.ACTIVE
        if subscription.current_period_end is None:
            subscription.current_period_end = now + timedelta(days=30)
        subscription.next_charge_at = subscription.current_period_end
        subscription.save(
            update_fields=[
                "dunning_attempts", "current_period_end", "next_charge_at",
                "updated_at",
            ]
        )
        _notify_subscription_charge(
            subscription,
            "Subscription renewed",
            f"Your {subscription.plan.name} subscription was renewed "
            f"({payment.currency_code} {payment.amount}).",
        )
        charged.append(subscription)
    return charged


def _dunning_retry(subscription, now, reason=""):
    """Schedule a dunning retry or mark the subscription past due."""
    subscription.dunning_attempts += 1
    if subscription.dunning_attempts >= 3:
        subscription.status = Subscription.Status.PAST_DUE
        subscription.auto_renew = False
        subscription.next_charge_at = None
        subscription.save(
            update_fields=[
                "dunning_attempts", "status", "auto_renew", "next_charge_at",
                "updated_at",
            ]
        )
        _notify_subscription_charge(
            subscription,
            "Subscription payment failed",
            "We could not charge your saved payment method after several "
            "attempts. Your subscription is now past due.",
        )
        return
    # Retry roughly every 2 days (attempts land ~day 0, 2, 4, then past due).
    subscription.next_charge_at = now + timedelta(days=2)
    subscription.status = Subscription.Status.PAST_DUE
    subscription.save(
        update_fields=[
            "dunning_attempts", "status", "next_charge_at", "updated_at",
        ]
    )
    _notify_subscription_charge(
        subscription,
        "Subscription payment failed",
        f"We could not charge your subscription ({reason}). "
        "We will retry automatically.",
    )


def enable_auto_renew(subscription, payment_method=None):
    """Turn on auto-renew for a subscription using a saved payment method."""
    if not getattr(settings, "SUBSCRIPTION_AUTO_RENEW", False):
        raise PaymentStateError(
            "Auto-renewal is not enabled on this platform yet."
        )
    method = payment_method or PaymentMethod.objects.filter(
        owner=subscription.subscriber, is_active=True, is_default=True
    ).first() or PaymentMethod.objects.filter(
        owner=subscription.subscriber, is_active=True
    ).first()
    if method is None:
        raise PaymentStateError(
            "Add a payment method before enabling auto-renewal."
        )
    provider = get_payment_provider(method.provider)
    if not getattr(provider, "supports_recurring", False):
        raise PaymentStateError(
            f"Provider '{method.provider}' does not support auto-renewal."
        )
    subscription.auto_renew = True
    subscription.payment_method = method
    subscription.dunning_attempts = 0
    subscription.next_charge_at = subscription.current_period_end or timezone.now()
    subscription.save(
        update_fields=[
            "auto_renew", "payment_method", "dunning_attempts",
            "next_charge_at", "updated_at",
        ]
    )
    return subscription


# ---------------------------------------------------------------------------
# Invoices (VAT-exclusive pricing, SA VAT)
# ---------------------------------------------------------------------------

def _sa_vat_rate():
    return Decimal(str(getattr(settings, "SA_VAT_RATE_PERCENT", 15)))


def recalculate_invoice_totals(invoice):
    """Recompute subtotal/tax/total from the invoice's lines."""
    subtotal = Decimal("0")
    tax_total = Decimal("0")
    for line in invoice.lines.all():
        qty = Decimal(str(line.quantity))
        unit = Decimal(str(line.unit_amount))
        rate = Decimal(str(line.tax_rate))
        net = (qty * unit).quantize(Decimal("0.01"))
        tax = (net * rate / Decimal("100")).quantize(Decimal("0.01"))
        line.line_total_amount = net + tax
        line.save(update_fields=["line_total_amount", "updated_at"])
        subtotal += net
        tax_total += tax
    invoice.subtotal_amount = subtotal
    invoice.tax_amount = tax_total
    invoice.total_amount = subtotal + tax_total
    invoice.save(
        update_fields=["subtotal_amount", "tax_amount", "total_amount", "updated_at"]
    )
    return invoice


@transaction.atomic
def create_invoice(
    *,
    billed_to,
    issued_by=None,
    lines,
    currency_code="ZAR",
    due_on=None,
    notes="",
    status=Invoice.Status.ISSUED,
):
    """Create an invoice with VAT-computed totals.

    ``lines`` is an iterable of dicts: ``description``, ``quantity``,
    ``unit_amount`` (tax-exclusive), optional ``tax_rate`` (percent; defaults
    to the SA VAT rate).
    """
    default_rate = _sa_vat_rate()
    invoice = Invoice.objects.create(
        billed_to=billed_to,
        issued_by=issued_by,
        currency_code=currency_code,
        due_on=due_on,
        notes=notes,
        status=status,
        invoice_number=f"INV-{timezone.now():%Y%m}-{uuid.uuid4().hex[:6].upper()}",
        issued_on=timezone.now().date() if status != Invoice.Status.DRAFT else None,
    )
    for spec in lines:
        InvoiceLine.objects.create(
            invoice=invoice,
            description=spec["description"],
            quantity=spec.get("quantity", 1),
            unit_amount=spec.get("unit_amount", 0),
            tax_rate=spec.get("tax_rate", default_rate),
        )
    return recalculate_invoice_totals(invoice)


# ---------------------------------------------------------------------------
# Payout details (manual EFT)
# ---------------------------------------------------------------------------

def get_or_create_payout_detail(user):
    detail, _created = PayoutDetail.objects.get_or_create(user=user)
    return detail


def save_payout_detail(user, **fields):
    """Create or update the user's payout banking details."""
    detail = get_or_create_payout_detail(user)
    for field in (
        "bank_name", "account_holder", "account_number", "branch_code",
        "account_type", "reference",
    ):
        if field in fields:
            setattr(detail, field, fields[field])
    detail.save()
    return detail
