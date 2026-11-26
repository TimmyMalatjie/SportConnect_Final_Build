from django.utils import timezone

from notifications.services import send_notification

from .exceptions import ChallengeStateError, ParticipationStateError
from .models import Challenge, ChallengeEntry, ChallengeParticipation


JOINED = ChallengeParticipation.Status.JOINED
COMPLETED = ChallengeParticipation.Status.COMPLETED
WITHDRAWN = ChallengeParticipation.Status.WITHDRAWN
DISQUALIFIED = ChallengeParticipation.Status.DISQUALIFIED


def _normalized_unit(unit):
    return (unit or "").strip().lower()


def _canonical_unit(participation, challenge, unit):
    """Unit that progress values are accumulated in for this participation."""
    return _normalized_unit(
        participation.progress_unit or challenge.goal_unit or unit
    )


def _check_entry_unit(participation, challenge, unit):
    """Reject entries whose unit differs from the participation's progress unit."""
    canonical = _canonical_unit(participation, challenge, unit)
    if canonical and _normalized_unit(unit) != canonical:
        raise ValueError(
            f"Entries for this challenge must use '{canonical}'."
        )
    return canonical


def join_challenge(user, challenge):
    participation = ChallengeParticipation.objects.filter(
        challenge=challenge, user=user
    ).first()
    created = False
    if participation is None:
        participation = ChallengeParticipation.objects.create(
            challenge=challenge,
            user=user,
            status=JOINED,
            joined_on=timezone.localdate(),
            progress_value=0,
            progress_unit=(challenge.goal_unit or "").strip(),
        )
        created = True
    elif participation.status == WITHDRAWN:
        participation.status = JOINED
        participation.joined_on = timezone.localdate()
        participation.save(
            update_fields=["status", "joined_on", "updated_at"]
        )
        created = True
    if created:
        send_notification(
            challenge.owner,
            "challenge",
            f"{user.username} joined {challenge.title}",
            actor=user,
            content_object=challenge,
        )
        _add_participant_to_challenge_chat(challenge, user)
    return participation


def get_or_create_challenge_conversation(challenge):
    """Group chat for a challenge; created lazily on first open."""
    from messaging.models import Conversation, ConversationParticipant
    from messaging.services import create_conversation

    conversation = challenge.conversations.filter(
        kind=Conversation.Kind.GROUP
    ).first()
    if conversation is None:
        users = [
            p.user
            for p in challenge.participations.filter(
                status=ChallengeParticipation.Status.JOINED
            ).select_related("user")
        ]
        if challenge.owner and challenge.owner not in users:
            users.append(challenge.owner)
        conversation = create_conversation(
            Conversation.Kind.GROUP,
            challenge.owner or users[0],
            users,
            title=f"{challenge.title} chat",
            challenge=challenge,
        )
    return conversation


def _add_participant_to_challenge_chat(challenge, user):
    from messaging.models import Conversation, ConversationParticipant

    conversation = challenge.conversations.filter(
        kind=Conversation.Kind.GROUP
    ).first()
    if conversation is None:
        return
    ConversationParticipant.objects.get_or_create(
        conversation=conversation, user=user
    )


def withdraw_from_challenge(participation):
    if participation.status != JOINED:
        raise ParticipationStateError(
            "Only joined participants can withdraw."
        )
    participation.status = WITHDRAWN
    participation.save(update_fields=["status", "updated_at"])
    return participation


def _require_joined(participation):
    if participation.status != JOINED:
        raise ParticipationStateError(
            f"Entries can only be changed while the participant is joined "
            f"(current status: {participation.get_status_display()})."
        )


def log_entry(participation, value, unit, logged_on=None, note="", external_id=None, attachment=None):
    _require_joined(participation)
    canonical = _check_entry_unit(participation, participation.challenge, unit)
    entry = ChallengeEntry.objects.create(
        participation=participation,
        logged_on=logged_on or timezone.localdate(),
        value=value,
        unit=(unit or "").strip() or canonical,
        note=note,
        external_id=external_id,
        attachment=attachment,
    )
    update_fields = ["progress_value", "updated_at"]
    participation.progress_value = (participation.progress_value or 0) + value
    if participation.progress_unit != canonical:
        participation.progress_unit = canonical
        update_fields.append("progress_unit")
    participation.save(update_fields=update_fields)
    return entry


def update_entry(entry, value, unit, logged_on=None, note=""):
    """Edit a logged entry and keep the participation total in sync."""
    participation = entry.participation
    _require_joined(participation)
    if _normalized_unit(unit) != _normalized_unit(entry.unit):
        raise ValueError(
            "Entry unit cannot be changed; delete the entry and log a new one."
        )
    delta = value - entry.value
    entry.value = value
    if logged_on is not None:
        entry.logged_on = logged_on
    entry.note = note
    entry.save()
    participation.progress_value = (participation.progress_value or 0) + delta
    participation.save(update_fields=["progress_value", "updated_at"])
    return entry


def delete_entry(entry):
    """Remove a logged entry and subtract it from the participation total."""
    participation = entry.participation
    _require_joined(participation)
    participation.progress_value = (participation.progress_value or 0) - entry.value
    participation.save(update_fields=["progress_value", "updated_at"])
    entry.delete()
    return participation


def disqualify_participation(participation, reason=""):
    if participation.status not in (JOINED, WITHDRAWN):
        raise ParticipationStateError(
            "Only joined or withdrawn participants can be disqualified."
        )
    participation.status = DISQUALIFIED
    participation.save(update_fields=["status", "updated_at"])
    return participation


def complete_participation(participation):
    if participation.status != JOINED:
        raise ParticipationStateError(
            "Only joined participants can be marked completed."
        )
    participation.status = COMPLETED
    participation.save(update_fields=["status", "updated_at"])
    award_challenge_completion(participation)
    return participation


def award_challenge_completion(participation):
    """Points and badge for finishing a challenge."""
    from gamification.models import Badge
    from gamification.services import award_badge, award_points

    award_points(
        participation.user,
        50,
        f"Completed challenge: {participation.challenge.title}",
        source=participation.challenge,
    )
    badge = Badge.objects.filter(slug="challenge-complete").first()
    if badge:
        award_badge(
            participation.user,
            badge,
            reason=f"Completed {participation.challenge.title}",
        )
    send_notification(
        participation.user,
        "challenge",
        f"Challenge completed: {participation.challenge.title}",
        content_object=participation.challenge,
    )


def sync_entries_from_wearables(user, challenge, participation):
    """Import matching wearable activities as challenge entries.

    Supports distance and consistency challenges. Returns the number of new
    entries created; already-imported activities are skipped via external_id.
    """
    from wearables.models import ImportedActivity, WearableConnection

    if challenge.challenge_type not in (
        Challenge.ChallengeType.DISTANCE,
        Challenge.ChallengeType.CONSISTENCY,
    ):
        return 0
    if not challenge.starts_on:
        return 0

    ends_on = challenge.ends_on or challenge.starts_on
    activities = ImportedActivity.objects.filter(
        connection__user=user,
        connection__status=WearableConnection.Status.CONNECTED,
        started_at__date__gte=challenge.starts_on,
        started_at__date__lte=ends_on,
    ).select_related("connection")

    created = 0
    for activity in activities:
        external_id = f"{activity.connection.provider}:{activity.external_id}"
        if ChallengeEntry.objects.filter(
            participation=participation, external_id=external_id
        ).exists():
            continue
        if challenge.challenge_type == Challenge.ChallengeType.DISTANCE:
            if activity.distance_m is None:
                continue
            unit = (
                participation.progress_unit
                or challenge.goal_unit
                or "kilometers"
            )
            lowered = unit.lower()
            value = (
                activity.distance_m / 1000
                if "km" in lowered or "kilometer" in lowered
                else activity.distance_m
            )
        else:
            value = 1
            unit = (
                participation.progress_unit
                or challenge.goal_unit
                or "workouts"
            )
        log_entry(
            participation,
            value,
            unit,
            logged_on=activity.started_at.date(),
            note=f"Imported from {activity.connection.get_provider_display()}: {activity.name or activity.activity_type}",
            external_id=external_id,
        )
        created += 1
    return created


def create_fundraiser_donation(fundraiser, donor, amount, provider_name=None):
    """Create a pending donation payment linked to a fundraiser.

    The donation is only counted after the payment provider confirms capture.
    """
    from payments.models import Payment
    from payments.services import create_payment

    payment = create_payment(
        payer=donor,
        payee=fundraiser.challenge.owner,
        amount=amount,
        purpose=Payment.Purpose.CHALLENGE_FUNDRAISER,
        description=f"Donation: {fundraiser.title} ({fundraiser.challenge.title})",
        provider_name=provider_name,
    )
    payment.challenge_fundraiser = fundraiser
    payment.currency_code = fundraiser.currency_code
    payment.save(
        update_fields=["challenge_fundraiser", "currency_code", "updated_at"]
    )
    return payment


def record_fundraiser_payment_fulfilled(payment):
    """Count a fundraiser donation once its payment is captured."""
    from payments.models import Payment

    fundraiser = getattr(payment, "challenge_fundraiser", None)
    if fundraiser is None or payment.status != Payment.Status.PAID:
        return fundraiser
    fundraiser.add_donation(payment.amount)
    owner = fundraiser.challenge.owner
    donor = payment.payer
    if owner and owner != donor:
        send_notification(
            owner,
            "system",
            f"{donor.username if donor else 'Someone'} donated {payment.amount} {fundraiser.currency_code} to {fundraiser.title}",
            actor=donor,
            content_object=fundraiser,
        )
    return fundraiser


def record_fundraiser_payment_refunded(payment):
    """Reverse a fundraiser donation after a full refund."""
    from payments.models import Payment

    fundraiser = getattr(payment, "challenge_fundraiser", None)
    if fundraiser is None or payment.status != Payment.Status.REFUNDED:
        return fundraiser
    fundraiser.remove_donation(payment.amount)
    owner = fundraiser.challenge.owner
    donor = payment.payer
    if owner and owner != donor:
        send_notification(
            owner,
            "system",
            f"Donation to {fundraiser.title} was refunded ({payment.amount} {fundraiser.currency_code})",
            actor=donor,
            content_object=fundraiser,
        )
    return fundraiser


def reinstate_participation(participation):
    if participation.status not in (WITHDRAWN, DISQUALIFIED):
        raise ParticipationStateError(
            "Only withdrawn or disqualified participants can be reinstated."
        )
    participation.status = JOINED
    participation.save(update_fields=["status", "updated_at"])
    return participation


def activate_challenge(challenge):
    if challenge.status not in (Challenge.Status.DRAFT, Challenge.Status.UPCOMING):
        raise ChallengeStateError(
            "Only draft or upcoming challenges can be activated."
        )
    challenge.status = Challenge.Status.ACTIVE
    challenge.save(update_fields=["status", "updated_at"])
    return challenge


def complete_challenge(challenge):
    if challenge.status != Challenge.Status.ACTIVE:
        raise ChallengeStateError(
            "Only active challenges can be marked completed."
        )
    challenge.status = Challenge.Status.COMPLETED
    challenge.save(update_fields=["status", "updated_at"])
    return challenge


def cancel_challenge(challenge):
    if challenge.status in (Challenge.Status.COMPLETED, Challenge.Status.CANCELLED):
        raise ChallengeStateError(
            "Completed or cancelled challenges cannot be cancelled."
        )
    challenge.status = Challenge.Status.CANCELLED
    challenge.save(update_fields=["status", "updated_at"])
    return challenge


def challenge_standings(challenge):
    """Rankings are a query over ChallengeParticipation, not a table."""
    return (
        ChallengeParticipation.objects.filter(challenge=challenge)
        .exclude(status=ChallengeParticipation.Status.WITHDRAWN)
        .order_by("-progress_value", "joined_on")
    )
