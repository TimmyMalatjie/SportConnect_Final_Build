from django.db import transaction
from django.utils import timezone

from notifications.services import send_notification

from .exceptions import CarpoolFullError, RegistrationStateError
from .models import (
    CarpoolOffer,
    CarpoolPassenger,
    Event,
    EventGalleryItem,
    EventRegistration,
    EventResult,
    EventUpdate,
    ResultCertificate,
    VolunteerShift,
    VolunteerSignup,
)


def publish_event(event):
    event.publish()
    return event


_REGISTRATION_TRANSITIONS = {
    EventRegistration.Status.GOING: {
        EventRegistration.Status.GOING,
        EventRegistration.Status.INTERESTED,
        EventRegistration.Status.WAITLISTED,
        EventRegistration.Status.CANCELLED,
        EventRegistration.Status.ATTENDED,
    },
    EventRegistration.Status.INTERESTED: {
        EventRegistration.Status.GOING,
        EventRegistration.Status.INTERESTED,
        EventRegistration.Status.WAITLISTED,
        EventRegistration.Status.CANCELLED,
    },
    EventRegistration.Status.WAITLISTED: {
        EventRegistration.Status.GOING,
        EventRegistration.Status.INTERESTED,
        EventRegistration.Status.WAITLISTED,
        EventRegistration.Status.CANCELLED,
        EventRegistration.Status.ATTENDED,
    },
    EventRegistration.Status.CANCELLED: {
        EventRegistration.Status.GOING,
        EventRegistration.Status.INTERESTED,
        EventRegistration.Status.WAITLISTED,
        EventRegistration.Status.CANCELLED,
    },
    EventRegistration.Status.ATTENDED: {EventRegistration.Status.ATTENDED},
}

_USER_RSVP_STATUSES = {
    EventRegistration.Status.GOING,
    EventRegistration.Status.INTERESTED,
    EventRegistration.Status.WAITLISTED,
    EventRegistration.Status.CANCELLED,
}


def _spots_remaining(event):
    """Spots left before capacity; None when the event is uncapped."""
    if event.capacity is None:
        return None
    going = event.registrations.filter(
        status=EventRegistration.Status.GOING
    ).count()
    return event.capacity - going


def _promote_waitlisted(event):
    """Move the earliest waitlisted attendee to GOING if a spot is free.

    Caller must hold a lock on the event row (see rsvp/cancel paths).
    """
    if _spots_remaining(event) is None or _spots_remaining(event) <= 0:
        return None
    candidate = (
        event.registrations.filter(status=EventRegistration.Status.WAITLISTED)
        .order_by("created_at")
        .first()
    )
    if candidate is None:
        return None
    candidate.status = EventRegistration.Status.GOING
    candidate.save(update_fields=["status", "updated_at"])
    if event.entry_fee and event.entry_fee > 0:
        from payments.services import create_event_registration_payment

        create_event_registration_payment(candidate)
    send_notification(
        candidate.user,
        "event",
        f"A spot opened up — you're registered for {event.title}",
        actor=event.organizer,
        content_object=event,
    )
    return candidate


def rsvp(user, event, status=EventRegistration.Status.GOING):
    if status not in _USER_RSVP_STATUSES:
        raise RegistrationStateError(
            f"Attendees cannot set status {status}"
        )
    with transaction.atomic():
        # Lock the event row so concurrent RSVPs cannot oversell capacity.
        event = Event.objects.select_for_update().get(pk=event.pk)
        existing = EventRegistration.objects.filter(
            event=event, user=user
        ).first()
        if (
            existing
            and existing.status == EventRegistration.Status.ATTENDED
        ):
            return existing
        was_going = (
            existing is not None
            and existing.status == EventRegistration.Status.GOING
        )
        effective_status = status
        if (
            status == EventRegistration.Status.GOING
            and not was_going
            and _spots_remaining(event) is not None
            and _spots_remaining(event) <= 0
        ):
            effective_status = EventRegistration.Status.WAITLISTED
        registration, _ = EventRegistration.objects.update_or_create(
            event=event,
            user=user,
            defaults={"status": effective_status},
        )
    requires_payment = (
        effective_status == EventRegistration.Status.GOING
        and event.entry_fee
        and event.entry_fee > 0
    )
    if requires_payment:
        from payments.services import create_event_registration_payment

        create_event_registration_payment(registration)
    if effective_status == EventRegistration.Status.GOING and not requires_payment:
        send_notification(
            event.organizer,
            "event",
            f"{user.username} is going to {event.title}",
            actor=user,
            content_object=event,
        )
        if not was_going:
            from gamification.services import award_points

            award_points(
                user, 10, f"RSVP'd going to {event.title}", source=registration
            )
    elif effective_status == EventRegistration.Status.WAITLISTED and status == EventRegistration.Status.GOING:
        send_notification(
            user,
            "event",
            f"{event.title} is full — you've been added to the waitlist",
            actor=event.organizer,
            content_object=event,
        )
    return registration


def fulfill_event_registration_payment(payment):
    """Side effects once an event-registration payment is captured."""
    registration = EventRegistration.objects.filter(payment=payment).first()
    if registration is None:
        return None
    event = registration.event
    send_notification(
        registration.user,
        "event",
        f"Payment confirmed — you're registered for {event.title}",
        actor=event.organizer,
        content_object=event,
    )
    send_notification(
        event.organizer,
        "event",
        f"{registration.user.username} paid for {event.title}",
        actor=registration.user,
        content_object=event,
    )
    return registration


def cancel_registration(registration):
    with transaction.atomic():
        event = Event.objects.select_for_update().get(
            pk=registration.event_id
        )
        registration.status = EventRegistration.Status.CANCELLED
        registration.save(update_fields=["status", "updated_at"])
        _promote_waitlisted(event)
    return registration


def handle_event_registration_payment_refunded(payment):
    """Notify attendees/organizers after a registration payment refund.

    Refunds do not auto-cancel registrations; the organizer decides whether to
    keep, move to waitlist, or cancel the attendee.
    """
    registration = (
        EventRegistration.objects.filter(payment=payment)
        .select_related("event", "user")
        .first()
    )
    if registration is None:
        return None
    event = registration.event
    send_notification(
        registration.user,
        "event",
        f"Registration payment refunded for {event.title}",
        body="The organizer will review your registration.",
        actor=event.organizer,
        content_object=event,
    )
    send_notification(
        event.organizer,
        "event",
        f"{registration.user.username}'s payment for {event.title} was refunded",
        actor=registration.user,
        content_object=event,
    )
    return registration


def add_event_update(event, author, body):
    update = EventUpdate.objects.create(event=event, author=author, body=body)
    for reg in EventRegistration.objects.filter(event=event).exclude(user=author).select_related("user")[:200]:
        send_notification(
            reg.user,
            "event",
            f"Update posted for {event.title}",
            actor=author,
            content_object=event,
        )
    return update


def add_event_result(event, user, position=None, finish_time=None, is_personal_best=False):
    result, _ = EventResult.objects.update_or_create(
        event=event,
        user=user,
        defaults={
            "position": position,
            "finish_time": finish_time,
            "is_personal_best": is_personal_best,
        },
    )
    send_notification(user, "event", f"Your result for {event.title} has been posted", content_object=event)
    return result


def issue_certificate(event, user, certificate_number, issued_on=None, file=None):
    cert, _ = ResultCertificate.objects.update_or_create(
        event=event,
        user=user,
        defaults={
            "certificate_number": certificate_number,
            "issued_on": issued_on or timezone.localdate(),
            "file": file,
        },
    )
    send_notification(user, "event", f"Certificate issued for {event.title}", content_object=event)
    return cert


def create_volunteer_shift(event, **kwargs):
    return VolunteerShift.objects.create(event=event, **kwargs)


def signup_for_shift(user, shift):
    signup, _ = VolunteerSignup.objects.update_or_create(
        shift=shift,
        user=user,
        defaults={"status": VolunteerSignup.Status.CONFIRMED},
    )
    send_notification(shift.event.organizer, "event", f"{user.username} signed up to volunteer: {shift.title}", actor=user, content_object=shift.event)
    return signup


def cancel_volunteer_signup(signup):
    signup.status = VolunteerSignup.Status.CANCELLED
    signup.save(update_fields=["status", "updated_at"])
    return signup


def add_gallery_item(event, media, caption="", position=0):
    return EventGalleryItem.objects.create(event=event, media=media, caption=caption, position=position)


def set_registration_status(registration, status):
    allowed = _REGISTRATION_TRANSITIONS.get(registration.status, set())
    if status not in allowed:
        raise RegistrationStateError(
            f"Cannot move registration from {registration.status} to {status}"
        )
    freed_spot = (
        registration.status == EventRegistration.Status.GOING
        and status != EventRegistration.Status.GOING
    )
    with transaction.atomic():
        if freed_spot:
            event = Event.objects.select_for_update().get(
                pk=registration.event_id
            )
        registration.status = status
        registration.save(update_fields=["status", "updated_at"])
        if freed_spot:
            _promote_waitlisted(event)
    return registration


def create_carpool_offer(driver, event, **kwargs):
    offer = CarpoolOffer.objects.create(event=event, driver=driver, **kwargs)
    attendees = EventRegistration.objects.filter(
        event=event, status=EventRegistration.Status.GOING
    ).exclude(user=driver).select_related("user")[:200]
    for reg in attendees:
        send_notification(
            reg.user,
            "event",
            f"{driver.username} is offering a lift to {event.title}",
            actor=driver,
            content_object=event,
        )
    return offer


def join_carpool_offer(user, offer):
    if offer.passengers.count() >= offer.seats_available:
        raise CarpoolFullError("This carpool offer has no seats left.")
    passenger, _ = CarpoolPassenger.objects.get_or_create(offer=offer, user=user)
    send_notification(
        offer.driver,
        "event",
        f"{user.username} requested a seat on your lift to {offer.event.title}",
        actor=user,
        content_object=offer.event,
    )
    return passenger


def leave_carpool_offer(user, offer):
    CarpoolPassenger.objects.filter(offer=offer, user=user).delete()


def cancel_carpool_offer(offer):
    offer.delete()
    return offer
