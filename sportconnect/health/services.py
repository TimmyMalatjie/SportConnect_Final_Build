import logging

from django.shortcuts import get_object_or_404

from privacy.services import record_audit_event

from .models import HealthDataShare, MedicalProfile

logger = logging.getLogger("sportconnect.health")


def get_or_create_medical_profile(user):
    from profiles.models import Profile

    profile, _ = Profile.objects.get_or_create(
        user=user,
        defaults={"slug": getattr(user, "username", "user")},
    )
    medical_profile, _ = MedicalProfile.objects.get_or_create(profile=profile)
    return medical_profile


def log_health_access(actor, target, action, metadata=None):
    return record_audit_event(actor, action, target=target, metadata=metadata or {})


def share_health_data(
    medical_profile,
    recipient,
    purpose,
    granted_on=None,
    expires_on=None,
    data_scope=None,
    emergency_access=False,
):
    from django.utils import timezone

    share = HealthDataShare.objects.create(
        medical_profile=medical_profile,
        recipient=recipient,
        purpose=purpose,
        granted_on=granted_on or timezone.localdate(),
        is_active=True,
        expires_on=expires_on,
        data_scope=data_scope or {},
        emergency_access=emergency_access,
    )
    log_health_access(
        medical_profile.profile.user,
        share,
        "health.share_created",
        {"recipient_id": recipient.pk, "purpose": purpose},
    )
    return share


def revoke_health_data_share(share, actor):
    share.revoke()
    log_health_access(actor, share, "health.share_revoked", {"recipient_id": share.recipient_id})
    return share


_SCOPE_SECTIONS = {
    "injuries": (("injuries", "injury_records"),),
    "medications": (("medications", "medications"),),
    "allergies": (("allergies", "allergies"),),
    "vaccinations": (("vaccinations", "vaccinations"),),
    "clearances": (("medical_clearances", "medical_clearances"),),
    "emergency": (
        ("emergency_contacts", "emergency_contacts"),
        ("insurance_details", "insurance_details"),
    ),
    "physio_notes": (("physio_session_notes", "physio_session_notes"),),
    "rehabilitation": (("rehabilitation_programs", "rehabilitation_programs"),),
}


def shared_profile_sections(share):
    """Sections of a MedicalProfile a share recipient is allowed to see."""
    scope = share.data_scope or {}
    medical_profile = share.medical_profile
    sections = {}
    if scope.get("profile"):
        sections["profile"] = medical_profile
    for key, pairs in _SCOPE_SECTIONS.items():
        if not scope.get(key):
            continue
        for context_name, related_name in pairs:
            sections[context_name] = getattr(medical_profile, related_name).all()
    return sections


def _audit_target_owner_user(target):
    """User who owns a health-related audit target, or None."""
    if target is None:
        return None
    from .models import HealthDataShare, MedicalProfile

    if isinstance(target, MedicalProfile):
        return target.profile.user
    if isinstance(target, HealthDataShare):
        return target.medical_profile.profile.user
    medical_profile = getattr(target, "medical_profile", None)
    if medical_profile is not None:
        return medical_profile.profile.user
    program = getattr(target, "program", None)
    if program is not None:
        return program.medical_profile.profile.user
    return None


def health_access_log_for(user, limit=200):
    """Audit entries where someone other than ``user`` touched their health data."""
    from privacy.models import AuditLogEntry

    candidates = (
        AuditLogEntry.objects.filter(action__startswith="health.")
        .exclude(actor=user)
        .select_related("actor", "content_type")
        .order_by("-created_at")[:1000]
    )
    entries = []
    for entry in candidates:
        owner = _audit_target_owner_user(entry.target)
        if owner is not None and owner.pk == user.pk:
            entries.append(entry)
            if len(entries) >= limit:
                break
    return entries
