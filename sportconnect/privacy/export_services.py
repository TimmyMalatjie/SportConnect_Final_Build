import csv
import io
import json
import uuid
import zipfile
from datetime import timedelta

from django.db import models
from django.utils import timezone

from .models import (
    DataDeletionRequest,
    DataExportRequest,
    LegalAcceptance,
    LegalDocument,
)


def _csv_text(header, rows):
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(header)
    writer.writerows(rows)
    return buffer.getvalue()


def _account_csv_sections(user):
    """Yield (filename, header, rows) for the user's tabular account data."""
    from posts.models import Post, Comment, Reaction, Mention, EncouragementMessage, PostRevision

    yield (
        "posts.csv",
        ["id", "post_type", "status", "body", "created_at", "published_at"],
        [
            [
                p.pk,
                p.post_type,
                p.status,
                p.body,
                p.created_at.isoformat() if p.created_at else "",
                p.published_at.isoformat() if p.published_at else "",
            ]
            for p in Post.objects.filter(author=user).order_by("created_at")
        ],
    )

    yield (
        "comments.csv",
        ["id", "body", "content_type", "object_id", "created_at"],
        [
            [
                c.pk,
                c.body,
                c.content_type.model if c.content_type else "",
                c.object_id,
                c.created_at.isoformat() if c.created_at else "",
            ]
            for c in Comment.objects.filter(author=user).select_related("content_type").order_by("created_at")
        ],
    )

    yield (
        "reactions.csv",
        ["id", "reaction_type", "content_type", "object_id", "created_at"],
        [
            [
                r.pk,
                r.reaction_type,
                r.content_type.model if r.content_type else "",
                r.object_id,
                r.created_at.isoformat() if r.created_at else "",
            ]
            for r in Reaction.objects.filter(user=user).select_related("content_type").order_by("-created_at")
        ],
    )

    yield (
        "mentions.csv",
        ["id", "mentioned_id", "content_type", "object_id", "created_at"],
        [
            [
                m.pk,
                m.mentioned_id,
                m.content_type.model if m.content_type else "",
                m.object_id,
                m.created_at.isoformat() if m.created_at else "",
            ]
            for m in Mention.objects.filter(models.Q(author=user) | models.Q(mentioned=user)).select_related("content_type").order_by("-created_at")
        ],
    )

    yield (
        "encouragement_messages.csv",
        ["id", "body", "content_type", "object_id", "created_at"],
        [
            [
                e.pk,
                e.body,
                e.content_type.model if e.content_type else "",
                e.object_id,
                e.created_at.isoformat() if e.created_at else "",
            ]
            for e in EncouragementMessage.objects.filter(
                models.Q(sender=user) | models.Q(recipient=user)
            ).select_related("content_type").order_by("-created_at")
        ],
    )

    yield (
        "post_revisions.csv",
        ["id", "post_id", "body", "edited_at"],
        [
            [
                rev.pk,
                rev.post_id,
                rev.body,
                rev.edited_at.isoformat() if rev.edited_at else "",
            ]
            for rev in PostRevision.objects.filter(
                models.Q(post__author=user) | models.Q(edited_by=user)
            ).order_by("-edited_at")
        ],
    )

    from communities.models import CommunityMembership

    yield (
        "communities.csv",
        ["community", "role", "status", "joined_on"],
        [
            [
                m.community.name,
                m.get_role_display(),
                m.get_status_display(),
                m.joined_on.isoformat() if m.joined_on else "",
            ]
            for m in CommunityMembership.objects.filter(user=user).select_related("community")
        ],
    )

    from events.models import Event

    yield (
        "events.csv",
        ["id", "title", "status", "starts_at", "ends_at"],
        [
            [
                e.pk,
                e.title,
                e.get_status_display(),
                e.starts_at.isoformat() if e.starts_at else "",
                e.ends_at.isoformat() if e.ends_at else "",
            ]
            for e in Event.objects.filter(organizer=user).order_by("starts_at")
        ],
    )

    yield (
        "media_manifest.csv",
        ["id", "filename", "mime_type", "size_bytes", "created_at"],
        [
            [
                a.pk,
                a.original_filename,
                a.mime_type,
                a.file_size,
                a.created_at.isoformat() if a.created_at else "",
            ]
            for a in user.media_assets.order_by("created_at")
        ],
    )

    from bookings.models import Booking, Service, AvailabilityRule, AvailabilityException, ServicePackage

    yield (
        "bookings.csv",
        ["id", "role", "service", "starts_at", "status", "session_mode", "payment_id", "created_at"],
        [
            [
                b.pk,
                "provider" if b.service.owner_id == user.pk else "client",
                b.service.name,
                b.starts_at.isoformat() if b.starts_at else "",
                b.get_status_display(),
                b.get_session_mode_display(),
                b.payment_id,
                b.created_at.isoformat() if b.created_at else "",
            ]
            for b in Booking.objects.filter(
                models.Q(owner=user) | models.Q(service__owner=user)
            ).select_related("service").order_by("starts_at")
        ],
    )

    yield (
        "services.csv",
        ["id", "name", "duration_minutes", "rate_amount", "rate_currency_code", "is_active", "created_at"],
        [
            [
                s.pk,
                s.name,
                s.duration_minutes,
                s.rate_amount,
                s.rate_currency_code,
                s.is_active,
                s.created_at.isoformat() if s.created_at else "",
            ]
            for s in Service.objects.filter(owner=user).order_by("name")
        ],
    )

    yield (
        "service_packages.csv",
        ["id", "service", "name", "session_count", "price_amount", "currency_code", "is_active"],
        [
            [
                p.pk,
                p.service.name,
                p.name,
                p.session_count,
                p.price_amount,
                p.currency_code,
                p.is_active,
            ]
            for p in ServicePackage.objects.filter(service__owner=user).select_related("service")
        ],
    )

    yield (
        "availability.csv",
        ["id", "kind", "weekday", "start_time", "end_time", "starts_at", "ends_at", "reason"],
        [
            [
                r.pk,
                "rule",
                r.get_weekday_display(),
                r.start_time.isoformat() if r.start_time else "",
                r.end_time.isoformat() if r.end_time else "",
                "",
                "",
                "",
            ]
            for r in AvailabilityRule.objects.filter(owner=user)
        ]
        + [
            [
                x.pk,
                "exception",
                "",
                "",
                "",
                x.starts_at.isoformat() if x.starts_at else "",
                x.ends_at.isoformat() if x.ends_at else "",
                x.reason,
            ]
            for x in AvailabilityException.objects.filter(owner=user)
        ],
    )

    from payments.models import Payment

    yield (
        "payments.csv",
        ["public_id", "role", "purpose", "status", "amount", "currency_code", "provider", "provider_reference", "paid_at", "fulfilled_at", "created_at"],
        [
            [
                str(p.public_id),
                "payer" if p.payer_id == user.pk else "payee",
                p.get_purpose_display(),
                p.get_status_display(),
                p.amount,
                p.currency_code,
                p.provider,
                p.provider_reference,
                p.paid_at.isoformat() if p.paid_at else "",
                p.fulfilled_at.isoformat() if p.fulfilled_at else "",
                p.created_at.isoformat() if p.created_at else "",
            ]
            for p in Payment.objects.filter(
                models.Q(payer=user) | models.Q(payee=user)
            ).distinct().order_by("-created_at")
        ],
    )

    from shop.models import Order, OrderItem, Product

    yield (
        "orders.csv",
        ["public_id", "status", "total_amount", "currency_code", "created_at"],
        [
            [
                str(o.public_id),
                o.get_status_display(),
                o.total_amount,
                o.currency_code,
                o.created_at.isoformat() if o.created_at else "",
            ]
            for o in Order.objects.filter(buyer=user).order_by("-created_at")
        ],
    )

    yield (
        "order_items.csv",
        ["order_public_id", "product_name", "quantity", "unit_price"],
        [
            [
                str(i.order.public_id),
                i.product_name,
                i.quantity,
                i.unit_price,
            ]
            for i in OrderItem.objects.filter(order__buyer=user).select_related("order")
        ],
    )

    yield (
        "products.csv",
        ["id", "name", "category", "price_amount", "currency_code", "stock_quantity", "is_active", "created_at"],
        [
            [
                p.pk,
                p.name,
                p.category,
                p.price_amount,
                p.currency_code,
                p.stock_quantity,
                p.is_active,
                p.created_at.isoformat() if p.created_at else "",
            ]
            for p in Product.objects.filter(seller=user).order_by("name")
        ],
    )

    from events.models import EventRegistration

    yield (
        "event_registrations.csv",
        ["id", "event", "status", "payment_id", "created_at"],
        [
            [
                r.pk,
                r.event.title,
                r.get_status_display(),
                r.payment_id,
                r.created_at.isoformat() if r.created_at else "",
            ]
            for r in EventRegistration.objects.filter(user=user).select_related("event").order_by("-created_at")
        ],
    )

    from challenges.models import ChallengeParticipation

    yield (
        "challenge_participations.csv",
        ["id", "challenge", "status", "joined_on", "progress_value", "progress_unit"],
        [
            [
                p.pk,
                p.challenge.title,
                p.get_status_display(),
                p.joined_on.isoformat() if p.joined_on else "",
                p.progress_value,
                p.progress_unit,
            ]
            for p in ChallengeParticipation.objects.filter(user=user).select_related("challenge").order_by("-created_at")
        ],
    )

    from messaging.models import ConversationParticipant, Message, MessageRequest

    yield (
        "conversations.csv",
        ["public_id", "kind", "title", "role", "joined_at"],
        [
            [
                str(c.conversation.public_id),
                c.conversation.get_kind_display(),
                c.conversation.title,
                c.get_role_display(),
                c.created_at.isoformat() if c.created_at else "",
            ]
            for c in ConversationParticipant.objects.filter(user=user).select_related("conversation").order_by("-created_at")
        ],
    )

    yield (
        "messages.csv",
        ["public_id", "conversation_id", "kind", "body", "created_at"],
        [
            [
                str(m.public_id),
                m.conversation_id,
                m.get_kind_display(),
                m.body,
                m.created_at.isoformat() if m.created_at else "",
            ]
            for m in Message.objects.filter(sender=user).order_by("created_at")
        ],
    )

    yield (
        "message_requests.csv",
        ["id", "direction", "message", "status", "created_at"],
        [
            [
                r.pk,
                "sent" if r.sender_id == user.pk else "received",
                r.message,
                r.get_status_display(),
                r.created_at.isoformat() if r.created_at else "",
            ]
            for r in MessageRequest.objects.filter(
                models.Q(sender=user) | models.Q(recipient=user)
            ).order_by("-created_at")
        ],
    )

    from notifications.models import Notification, NotificationPreference, NotificationDigest, DeviceToken

    yield (
        "notifications.csv",
        ["public_id", "kind", "title", "body", "is_read", "created_at"],
        [
            [
                str(n.public_id),
                n.get_kind_display(),
                n.title,
                n.body,
                n.is_read,
                n.created_at.isoformat() if n.created_at else "",
            ]
            for n in Notification.objects.filter(recipient=user).order_by("-created_at")
        ],
    )

    pref = NotificationPreference.objects.filter(user=user).first()
    yield (
        "notification_preferences.csv",
        ["email_enabled", "push_enabled", "in_app_enabled", "digest_enabled", "digest_frequency"],
        [[
            pref.email_enabled,
            pref.push_enabled,
            pref.in_app_enabled,
            pref.digest_enabled,
            pref.digest_frequency,
        ]] if pref else [],
    )

    yield (
        "device_tokens.csv",
        ["id", "platform", "is_active", "last_seen_at"],
        [
            [
                t.pk,
                t.platform,
                t.is_active,
                t.last_seen_at.isoformat() if t.last_seen_at else "",
            ]
            for t in DeviceToken.objects.filter(user=user)
        ],
    )

    yield (
        "notification_digests.csv",
        ["id", "frequency", "period_start", "period_end", "notification_count", "sent_at"],
        [
            [
                d.pk,
                d.get_frequency_display(),
                d.period_start.isoformat() if d.period_start else "",
                d.period_end.isoformat() if d.period_end else "",
                d.notification_count,
                d.sent_at.isoformat() if d.sent_at else "",
            ]
            for d in NotificationDigest.objects.filter(user=user).order_by("-period_start")
        ],
    )


def _health_csv_sections(user):
    """Yield (filename, header, rows) for the user's health records."""
    from health.models import (
        MedicalProfile,
        Allergy,
        Medication,
        Vaccination,
        InjuryRecord,
        EmergencyContact,
        InsuranceDetail,
        MedicalClearance,
        PhysioSessionNote,
        RehabilitationProgram,
        RehabilitationLog,
        HealthProvider,
        HealthDataShare,
    )

    profiles = list(MedicalProfile.objects.filter(profile__user=user))
    if not profiles:
        profiles_qs = MedicalProfile.objects.none()
    else:
        profiles_qs = MedicalProfile.objects.filter(pk__in=[p.pk for p in profiles])

    yield (
        "medical_profile.csv",
        ["blood_type", "notes", "created_at"],
        [
            [p.blood_type, p.notes, p.created_at.isoformat() if p.created_at else ""]
            for p in profiles
        ],
    )

    yield (
        "allergies.csv",
        ["substance", "severity", "notes", "created_at"],
        [
            [a.substance, a.severity, a.notes, a.created_at.isoformat() if a.created_at else ""]
            for a in Allergy.objects.filter(medical_profile__in=profiles_qs).order_by("substance")
        ],
    )

    yield (
        "medications.csv",
        ["name", "dosage", "frequency", "started_on", "ended_on", "is_current"],
        [
            [
                m.name,
                m.dosage,
                m.frequency,
                m.started_on.isoformat() if m.started_on else "",
                m.ended_on.isoformat() if m.ended_on else "",
                m.is_current,
            ]
            for m in Medication.objects.filter(medical_profile__in=profiles_qs).order_by("name")
        ],
    )

    yield (
        "vaccinations.csv",
        ["name", "administered_on", "next_due_on"],
        [
            [
                v.name,
                v.administered_on.isoformat() if v.administered_on else "",
                v.next_due_on.isoformat() if v.next_due_on else "",
            ]
            for v in Vaccination.objects.filter(medical_profile__in=profiles_qs).order_by("-administered_on")
        ],
    )

    yield (
        "injury_records.csv",
        ["title", "body_part", "description", "severity", "occurred_on", "recovered_on"],
        [
            [
                i.title,
                i.body_part,
                i.description,
                i.severity,
                i.occurred_on.isoformat() if i.occurred_on else "",
                i.recovered_on.isoformat() if i.recovered_on else "",
            ]
            for i in InjuryRecord.objects.filter(medical_profile__in=profiles_qs).order_by("-created_at")
        ],
    )

    yield (
        "emergency_contacts.csv",
        ["name", "relationship", "phone"],
        [
            [e.name, e.relationship, e.phone]
            for e in EmergencyContact.objects.filter(medical_profile__in=profiles_qs).order_by("name")
        ],
    )

    yield (
        "insurance_details.csv",
        ["provider_name", "medical_scheme", "policy_number", "member_number"],
        [
            [i.provider_name, i.medical_scheme, i.policy_number, i.member_number]
            for i in InsuranceDetail.objects.filter(medical_profile__in=profiles_qs).order_by("provider_name")
        ],
    )

    yield (
        "medical_clearances.csv",
        ["cleared_for", "issued_on", "expires_on", "practitioner", "notes"],
        [
            [
                c.cleared_for,
                c.issued_on.isoformat() if c.issued_on else "",
                c.expires_on.isoformat() if c.expires_on else "",
                c.practitioner.username if c.practitioner else "",
                c.notes,
            ]
            for c in MedicalClearance.objects.filter(medical_profile__in=profiles_qs).select_related("practitioner").order_by("-issued_on")
        ],
    )

    yield (
        "physio_session_notes.csv",
        ["session_on", "author", "notes"],
        [
            [
                n.session_on.isoformat() if n.session_on else "",
                n.author.username,
                n.notes,
            ]
            for n in PhysioSessionNote.objects.filter(
                models.Q(medical_profile__in=profiles_qs) | models.Q(author=user)
            ).select_related("author").order_by("-session_on")
        ],
    )

    yield (
        "rehabilitation_programs.csv",
        ["name", "goal", "starts_on", "ends_on", "status"],
        [
            [
                p.name,
                p.goal,
                p.starts_on.isoformat() if p.starts_on else "",
                p.ends_on.isoformat() if p.ends_on else "",
                p.get_status_display(),
            ]
            for p in RehabilitationProgram.objects.filter(medical_profile__in=profiles_qs).order_by("-created_at")
        ],
    )

    yield (
        "rehabilitation_logs.csv",
        ["program", "logged_on", "exercises_done", "notes"],
        [
            [
                l.program.name,
                l.logged_on.isoformat() if l.logged_on else "",
                l.exercises_done,
                l.notes,
            ]
            for l in RehabilitationLog.objects.filter(program__medical_profile__in=profiles_qs).select_related("program").order_by("-logged_on")
        ],
    )

    yield (
        "health_data_shares.csv",
        ["direction", "recipient", "purpose", "granted_on", "revoked_on", "expires_on", "is_active", "emergency_access", "data_scope"],
        [
            [
                "given" if s.medical_profile.profile.user_id == user.pk else "received",
                s.recipient.username,
                s.purpose,
                s.granted_on.isoformat() if s.granted_on else "",
                s.revoked_on.isoformat() if s.revoked_on else "",
                s.expires_on.isoformat() if s.expires_on else "",
                s.is_current,
                s.emergency_access,
                json.dumps(s.data_scope, default=str),
            ]
            for s in HealthDataShare.objects.filter(
                models.Q(medical_profile__in=profiles_qs) | models.Q(recipient=user)
            ).select_related("medical_profile__profile__user", "recipient").order_by("-granted_on")
        ],
    )

    provider = HealthProvider.objects.filter(user=user).first()
    yield (
        "health_provider_profile.csv",
        ["provider_type", "practice_name", "specializations", "clinic_name", "clinic_address", "clinic_phone", "clinic_email", "telemedicine_available", "is_verified"],
        [[
            provider.get_provider_type_display(),
            provider.practice_name,
            provider.specializations,
            provider.clinic_name,
            provider.clinic_address,
            provider.clinic_phone,
            provider.clinic_email,
            provider.telemedicine_available,
            provider.is_verified,
        ]] if provider else [],
    )


def generate_data_export(export_request):
    export_request.status = DataExportRequest.Status.PROCESSING
    export_request.save(update_fields=["status", "updated_at"])
    user = export_request.user
    payload = {
        "user_id": user.pk,
        "username": user.username,
        "email": user.email,
        "generated_at": timezone.now().isoformat(),
        "privacy_setting": None,
        "consent_records": list(user.consent_records.values("consent_type", "is_granted", "version", "created_at")),
        "legal_acceptances": list(user.legal_acceptances.values("document_id", "created_at")),
    }
    try:
        profile = user.profile
        payload["profile"] = {
            "slug": profile.slug,
            "bio": profile.bio,
            "location": profile.location,
            "availability": profile.availability,
            "visibility": user.privacy_setting.visibility if hasattr(user, "privacy_setting") else None,
        }
        payload["privacy_setting"] = {
            "visibility": user.privacy_setting.visibility,
            "allow_messages": user.privacy_setting.allow_messages,
            "show_online_status": user.privacy_setting.show_online_status,
            "allow_health_data_sharing": user.privacy_setting.allow_health_data_sharing,
        }
    except Exception:
        pass

    buffer = io.BytesIO()
    warnings = []
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(
            "export.json",
            json.dumps(payload, default=str, indent=2),
        )
        for filename, header, rows in _account_csv_sections(user):
            try:
                archive.writestr(filename, _csv_text(header, rows))
            except Exception as exc:
                warnings.append(f"{filename}: {exc}")
        for filename, header, rows in _health_csv_sections(user):
            try:
                archive.writestr(filename, _csv_text(header, rows))
            except Exception as exc:
                warnings.append(f"{filename}: {exc}")
        try:
            from athletes.views import _export_sections
            for filename, header, rows in _export_sections(user.profile):
                try:
                    archive.writestr(filename, _csv_text(header, rows))
                except Exception as exc:
                    warnings.append(f"{filename}: {exc}")
        except Exception as exc:
            warnings.append(f"athlete sections: {exc}")
        if warnings:
            archive.writestr(
                "export_warnings.txt",
                "Some sections could not be exported:\n" + "\n".join(warnings),
            )

    from media.services import create_media_asset
    from django.core.files.base import ContentFile

    content = buffer.getvalue()
    asset = create_media_asset(
        owner=user,
        file=ContentFile(content, name=f"data-export-{user.pk}-{uuid.uuid4().hex[:8]}.zip"),
        kind="file",
    )
    export_request.file = asset
    export_request.status = DataExportRequest.Status.READY
    export_request.expires_at = timezone.now() + timedelta(days=7)
    export_request.save(update_fields=["file", "status", "expires_at", "updated_at"])
    return export_request


def _anonymize_profile(user):
    try:
        profile = user.profile
    except Exception:
        return
    profile.bio = ""
    profile.location = ""
    profile.availability = ""
    profile.goal_alignment_summary = ""
    profile.personality_fit = ""
    profile.gender = ""
    profile.avatar = None
    profile.cover_image = None
    profile.slug = f"deleted-{user.pk}"
    profile.save()


def _delete_health_and_activity_data(user):
    """Remove health/medical and wearable data outright — it cannot be anonymized meaningfully."""
    from health.models import (
        HealthDataShare,
        HealthProvider,
        MedicalProfile,
    )
    from wearables.models import (
        DailyActivitySummary,
        ImportedActivity,
        NutritionLogEntry,
        RecoveryMetric,
        SleepRecord,
        WearableConnection,
    )

    NutritionLogEntry.objects.filter(user=user).delete()
    RecoveryMetric.objects.filter(user=user).delete()
    SleepRecord.objects.filter(user=user).delete()
    DailyActivitySummary.objects.filter(user=user).delete()
    ImportedActivity.objects.filter(connection__user=user).delete()
    WearableConnection.objects.filter(user=user).delete()

    HealthDataShare.objects.filter(recipient=user).delete()
    HealthProvider.objects.filter(user=user).delete()
    try:
        profile = user.profile
    except Exception:
        profile = None
    if profile is not None and hasattr(profile, "medical_profile"):
        profile.medical_profile.delete()


def _remove_user_content(user):
    """Strip user-generated content while preserving referential integrity."""
    from communities.models import CommunityMembership
    from events.models import EventRegistration
    from challenges.models import ChallengeParticipation
    from messaging.models import (
        ConversationParticipant,
        Message,
        MessageRequest,
    )
    from notifications.models import (
        DeviceToken,
        Notification,
        NotificationDigest,
        NotificationPreference,
    )
    from posts.models import (
        Comment,
        EncouragementMessage,
        Mention,
        Post,
        PostRevision,
        Reaction,
    )

    Post.objects.filter(author=user).update(
        status=Post.Status.REMOVED, body="[content removed]"
    )
    PostRevision.objects.filter(models.Q(post__author=user) | models.Q(edited_by=user)).delete()
    Comment.objects.filter(author=user).delete()
    Reaction.objects.filter(user=user).delete()
    Mention.objects.filter(models.Q(author=user) | models.Q(mentioned=user)).delete()
    EncouragementMessage.objects.filter(
        models.Q(sender=user) | models.Q(recipient=user)
    ).delete()

    Message.objects.filter(sender=user).delete()
    MessageRequest.objects.filter(models.Q(sender=user) | models.Q(recipient=user)).delete()
    ConversationParticipant.objects.filter(user=user).update(left_at=timezone.now())

    Notification.objects.filter(recipient=user).delete()
    NotificationPreference.objects.filter(user=user).delete()
    NotificationDigest.objects.filter(user=user).delete()
    DeviceToken.objects.filter(user=user).delete()

    EventRegistration.objects.filter(user=user).delete()
    ChallengeParticipation.objects.filter(user=user).delete()
    CommunityMembership.objects.filter(user=user).delete()


def _anonymize_transactional_data(user):
    """Clear personal fields on transactional records while keeping financial/audit rows."""
    from bookings.models import AvailabilityException, AvailabilityRule, Booking, Service
    from payments.models import Payment
    from shop.models import Order

    Booking.objects.filter(owner=user).update(notes="", cancellation_reason="")
    Service.objects.filter(owner=user).update(
        name="[deleted service]", description="", is_active=False
    )
    AvailabilityRule.objects.filter(owner=user).delete()
    AvailabilityException.objects.filter(owner=user).delete()

    Order.objects.filter(buyer=user).update(shipping_address="", notes="")
    Payment.objects.filter(models.Q(payer=user) | models.Q(payee=user)).update(
        description="", failure_reason=""
    )


def _delete_export_files(user):
    """Delete generated export archives — they contain the user's full data snapshot."""
    from media.models import MediaAsset

    asset_ids = list(
        DataExportRequest.objects.filter(user=user)
        .exclude(file__isnull=True)
        .values_list("file_id", flat=True)
    )
    if asset_ids:
        MediaAsset.objects.filter(pk__in=asset_ids, owner=user).delete()


def process_data_deletion(deletion_request):
    deletion_request.status = DataDeletionRequest.Status.PROCESSING
    deletion_request.save(update_fields=["status", "updated_at"])
    user = deletion_request.user
    _anonymize_profile(user)
    _delete_health_and_activity_data(user)
    _remove_user_content(user)
    _anonymize_transactional_data(user)
    _delete_export_files(user)
    user.is_active = False
    user.email = f"deleted+{user.pk}@example.invalid"
    user.username = f"deleted_{user.pk}"
    user.set_unusable_password()
    user.save(update_fields=["is_active", "email", "username", "password"])
    try:
        setting = user.privacy_setting
        setting.delete()
    except Exception:
        pass
    deletion_request.status = DataDeletionRequest.Status.COMPLETED
    deletion_request.save(update_fields=["status", "updated_at"])
    return deletion_request


def accept_legal_document(user, document):
    obj, _ = LegalAcceptance.objects.get_or_create(user=user, document=document)
    return obj
