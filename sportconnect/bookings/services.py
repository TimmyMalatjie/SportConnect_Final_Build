from datetime import datetime, time, timedelta

from django.db import transaction
from django.utils import timezone

from .exceptions import BookingConflictError, BookingStateError
from .models import (
    AvailabilityException,
    AvailabilityRule,
    Booking,
    PackagePurchase,
    Service,
    ServicePackage,
)


def _booking_end(booking):
    return booking.starts_at + timedelta(
        minutes=booking.service.duration_minutes
    )


def has_conflict(service, starts_at, exclude_booking=None):
    """True when the professional already has an overlapping booking."""
    end = starts_at + timedelta(minutes=service.duration_minutes)
    bookings = Booking.objects.filter(
        service=service,
        status__in=[Booking.Status.PENDING, Booking.Status.CONFIRMED],
    )
    if exclude_booking is not None:
        bookings = bookings.exclude(pk=exclude_booking.pk)
    for existing in bookings:
        existing_end = _booking_end(existing)
        if starts_at < existing_end and end > existing.starts_at:
            return True
    return False


def is_within_availability(owner, starts_at, ends_at):
    """Check a booking window against the professional's availability rules.

    BLOCKED exceptions always win; EXTRA exceptions always allow. When the
    professional has no weekly rules the calendar is treated as open.
    Overnight windows are only allowed via an EXTRA exception.
    """
    window_filter = dict(
        owner=owner,
        starts_at__lt=ends_at,
        ends_at__gt=starts_at,
    )
    if AvailabilityException.objects.filter(
        kind=AvailabilityException.Kind.BLOCKED, **window_filter
    ).exists():
        return False
    if AvailabilityException.objects.filter(
        kind=AvailabilityException.Kind.EXTRA, **window_filter
    ).exists():
        return True

    rules = AvailabilityRule.objects.filter(owner=owner)
    if not rules.exists():
        return True

    local_start = timezone.localtime(starts_at)
    local_end = timezone.localtime(ends_at)
    if local_start.date() != local_end.date():
        return False
    return rules.filter(
        weekday=local_start.weekday(),
        start_time__lte=local_start.time(),
        end_time__gte=local_end.time(),
    ).exists()


@transaction.atomic
def create_booking(*, owner, service, starts_at, session_mode, notes="",
                   package_purchase=None):
    """Create a booking with the service row locked so conflict checks
    cannot race with a concurrent create."""
    Service.objects.select_for_update().get(pk=service.pk)
    if owner.pk == service.owner_id:
        raise BookingConflictError(
            "You cannot book your own service."
        )
    if not service.is_active:
        raise BookingConflictError("This service is no longer available.")
    if has_conflict(service, starts_at):
        raise BookingConflictError(
            "This service already has a booking at that time."
        )
    ends_at = starts_at + timedelta(minutes=service.duration_minutes)
    if not is_within_availability(service.owner, starts_at, ends_at):
        raise BookingConflictError(
            "The requested time is outside the professional's availability."
        )
    if package_purchase is not None:
        if package_purchase.user_id != owner.pk or not package_purchase.is_usable:
            raise BookingConflictError("This package purchase cannot be used.")
        if package_purchase.package.service_id != service.pk:
            raise BookingConflictError("This package does not cover this service.")
    return Booking.objects.create(
        owner=owner,
        service=service,
        starts_at=starts_at,
        session_mode=session_mode,
        notes=notes,
        package_purchase=package_purchase,
    )


def _payment_required_for_confirmation(booking):
    """True when the booking's payment policy requires a paid payment first."""
    from django.conf import settings

    if getattr(settings, "BOOKING_PAYMENT_MODE", "pay_later") != "pay_to_confirm":
        return False
    if booking.package_purchase_id is not None:
        return False  # prepaid via package purchase
    if not booking.service.rate_amount:
        return False
    payment = booking.payment
    return payment is None or payment.status != payment.Status.PAID


def _counterparty(booking):
    """The user on the other side of the booking."""
    return booking.service.owner if booking.owner_id != booking.service.owner_id else booking.owner


def _notify_booking_participants(booking, title, body="", exclude=None):
    from notifications.services import send_notification

    recipients = {booking.owner, booking.service.owner} - {exclude}
    for recipient in recipients:
        send_notification(
            recipient, "booking", title, body=body,
            content_object=booking,
        )


def _booking_when(booking):
    return timezone.localtime(booking.starts_at).strftime("%d %b %Y %H:%M")


def handle_booking_payment_received(booking):
    """Notify participants that a booking payment was captured.

    The booking is intentionally left pending/confirmed by the provider; payment
    capture never confirms the appointment itself.
    """
    from payments.models import Payment

    if booking.payment_id is None or booking.payment.status != Payment.Status.PAID:
        return booking
    when = _booking_when(booking)
    if booking.status == Booking.Status.CANCELLED:
        _notify_booking_participants(
            booking,
            f"Payment received for cancelled booking: {booking.service.name}",
            body=f"Paid on {when}. Review whether a refund is required.",
        )
    else:
        _notify_booking_participants(
            booking,
            f"Payment received: {booking.service.name} on {when}",
            body="The professional will confirm your booking shortly.",
        )
    return booking


def handle_booking_payment_failed(booking, reason=""):
    """Notify participants that a booking payment failed."""
    when = _booking_when(booking)
    body = f"Reason: {reason}" if reason else "The booking remains pending payment."
    _notify_booking_participants(
        booking,
        f"Payment failed: {booking.service.name} on {when}",
        body=body,
    )
    return booking


def handle_booking_payment_refunded(booking):
    """Notify participants that a booking payment was refunded.

    Refunds never auto-cancel bookings; the provider decides the next step.
    """
    when = _booking_when(booking)
    _notify_booking_participants(
        booking,
        f"Booking payment refunded: {booking.service.name} on {when}",
        body="Review the booking and decide whether to cancel, reschedule, or re-payment.",
    )
    return booking


def confirm_booking(booking, actor=None):
    if booking.status != Booking.Status.PENDING:
        raise BookingStateError(
            f"Cannot confirm booking in status {booking.status}"
        )
    if _payment_required_for_confirmation(booking):
        raise BookingStateError(
            "Payment is required before this booking can be confirmed."
        )
    booking.status = Booking.Status.CONFIRMED
    booking.save(update_fields=["status", "updated_at"])
    when = timezone.localtime(booking.starts_at).strftime("%d %b %Y %H:%M")
    _notify_booking_participants(
        booking,
        f"Booking confirmed: {booking.service.name} on {when}",
        exclude=actor,
    )
    return booking


def cancellation_fee(booking, actor=None):
    """Cancellation fee owed when ``actor`` cancels ``booking``.

    Returns a Decimal amount. The fee only applies when the booking owner
    (client) cancels a paid booking inside the service's late-cancellation
    window; provider/staff cancellations and unpaid bookings are free.
    """
    from decimal import Decimal

    from payments.models import Payment

    service = booking.service
    if service.cancellation_fee_percent <= 0:
        return Decimal("0")
    if actor is not None and actor.pk != booking.owner_id:
        return Decimal("0")
    payment = booking.payment
    if payment is None or payment.status != Payment.Status.PAID:
        return Decimal("0")
    if service.cancellation_free_hours is not None:
        hours_until = (
            booking.starts_at - timezone.now()
        ).total_seconds() / 3600
        if hours_until > service.cancellation_free_hours:
            return Decimal("0")
    base = payment.amount or service.rate_amount or Decimal("0")
    return (base * service.cancellation_fee_percent / 100).quantize(
        Decimal("0.01")
    )


def cancel_booking(booking, actor=None, reason=""):
    if booking.status not in (Booking.Status.PENDING, Booking.Status.CONFIRMED):
        raise BookingStateError(
            f"Cannot cancel booking in status {booking.status}"
        )
    fee = cancellation_fee(booking, actor=actor)
    booking.status = Booking.Status.CANCELLED
    update_fields = ["status", "cancellation_fee_amount", "updated_at"]
    booking.cancellation_fee_amount = fee or None
    if reason:
        booking.cancellation_reason = reason
        update_fields.append("cancellation_reason")
    booking.save(update_fields=update_fields)
    when = timezone.localtime(booking.starts_at).strftime("%d %b %Y %H:%M")
    body = f"Reason: {reason}" if reason else ""
    if fee:
        body = (
            f"{body} A cancellation fee of {booking.service.rate_currency_code} "
            f"{fee} applies per the service's cancellation policy."
        ).strip()
    _notify_booking_participants(
        booking,
        f"Booking cancelled: {booking.service.name} on {when}",
        body=body,
        exclude=actor,
    )
    return booking


def complete_booking(booking):
    if booking.status != Booking.Status.CONFIRMED:
        raise BookingStateError(
            f"Cannot complete booking in status {booking.status}"
        )
    booking.status = Booking.Status.COMPLETED
    booking.save(update_fields=["status", "updated_at"])
    if booking.package_purchase_id:
        purchase = booking.package_purchase
        if purchase.sessions_remaining > 0:
            purchase.sessions_remaining -= 1
            purchase.save(update_fields=["sessions_remaining", "updated_at"])
    _notify_booking_participants(
        booking,
        f"Session completed: {booking.service.name}",
    )
    from gamification.services import award_points

    award_points(
        booking.owner, 25, "Completed a booking session",
        source=booking,
    )
    return booking


def mark_no_show(booking):
    if booking.status != Booking.Status.CONFIRMED:
        raise BookingStateError(
            f"Cannot mark no-show for booking in status {booking.status}"
        )
    booking.status = Booking.Status.NO_SHOW
    booking.save(update_fields=["status", "updated_at"])
    _notify_booking_participants(
        booking,
        f"Marked as no-show: {booking.service.name}",
    )
    return booking


def reschedule_booking(booking, starts_at, actor=None):
    """Move a confirmed booking to a new start time with full revalidation."""
    if booking.status != Booking.Status.CONFIRMED:
        raise BookingStateError(
            f"Cannot reschedule booking in status {booking.status}"
        )
    service = booking.service
    if has_conflict(service, starts_at, exclude_booking=booking):
        raise BookingConflictError(
            "This service already has a booking at that time."
        )
    ends_at = starts_at + timedelta(minutes=service.duration_minutes)
    if not is_within_availability(service.owner, starts_at, ends_at):
        raise BookingConflictError(
            "The requested time is outside the professional's availability."
        )
    old_starts_at = booking.starts_at
    booking.starts_at = starts_at
    booking.save(update_fields=["starts_at", "updated_at"])
    when = timezone.localtime(starts_at).strftime("%d %b %Y %H:%M")
    _notify_booking_participants(
        booking,
        f"Booking rescheduled: {booking.service.name} now on {when}",
        exclude=actor,
    )
    return booking


def available_slots(service, day, slot_minutes=30):
    """Available start times for ``service`` on ``day`` (a date).

    Returns ISO-8601 local datetimes at ``slot_minutes`` increments that pass
    both availability rules and conflict checks.
    """
    tz = timezone.get_current_timezone()
    day_start = timezone.make_aware(
        datetime.combine(day, time.min), timezone=tz
    )
    day_end = day_start + timedelta(days=1)
    duration = timedelta(minutes=service.duration_minutes)
    now = timezone.now()
    slots = []
    cursor = day_start
    while cursor + duration <= day_end:
        ends_at = cursor + duration
        if (
            cursor > now
            and is_within_availability(service.owner, cursor, ends_at)
            and not has_conflict(service, cursor)
        ):
            slots.append(cursor.isoformat())
        cursor += timedelta(minutes=slot_minutes)
    return slots


@transaction.atomic
def purchase_package(user, package):
    """Start a package purchase: create the PackagePurchase row and a pending
    payment. Sessions are granted when the payment is fulfilled."""
    if not package.is_active:
        raise BookingStateError("This package is no longer available.")
    if user.pk == package.service.owner_id:
        raise BookingStateError("You cannot purchase your own package.")
    from payments.services import create_payment

    payment = create_payment(
        payer=user,
        payee=package.service.owner,
        amount=package.price_amount,
        purpose="package",
        description=f"Package: {package.name} ({package.session_count} sessions)",
    )
    purchase = PackagePurchase.objects.create(
        user=user,
        package=package,
        payment=payment,
        sessions_remaining=0,
    )
    if package.validity_days:
        purchase.expires_on = timezone.localdate() + timedelta(
            days=package.validity_days
        )
        purchase.save(update_fields=["expires_on", "updated_at"])
    return purchase


def fulfill_package_purchase(payment):
    """Grant sessions when a package payment is captured. Idempotent."""
    purchase = payment.package_purchases.order_by("created_at").first()
    if purchase is None or purchase.sessions_remaining > 0:
        return
    purchase.sessions_remaining = purchase.package.session_count
    purchase.save(update_fields=["sessions_remaining", "updated_at"])


def send_booking_reminders(now=None):
    """Notify owner and professional ~24h before confirmed bookings start.

    Runs hourly via Celery beat; reminder_sent_at prevents duplicates.
    """
    from notifications.services import send_notification

    now = now or timezone.now()
    window_end = now + timedelta(hours=25)
    bookings = (
        Booking.objects.filter(
            status=Booking.Status.CONFIRMED,
            starts_at__gt=now,
            starts_at__lte=window_end,
            reminder_sent_at__isnull=True,
        )
        .select_related("owner", "service__owner")
    )
    sent = 0
    for booking in bookings:
        when = timezone.localtime(booking.starts_at).strftime("%d %b %Y %H:%M")
        for recipient in {booking.owner, booking.service.owner}:
            send_notification(
                recipient,
                "booking",
                f"Reminder: {booking.service.name} on {when}",
                content_object=booking,
            )
        booking.reminder_sent_at = now
        booking.save(update_fields=["reminder_sent_at", "updated_at"])
        sent += 1
    return sent
