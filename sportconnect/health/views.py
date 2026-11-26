from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST

from .forms import (
    AllergyForm,
    EmergencyContactForm,
    HealthDataShareForm,
    InsuranceDetailForm,
    InjuryRecordForm,
    MedicalClearanceForm,
    MedicalProfileForm,
    MedicationForm,
    PhysioSessionNoteForm,
    RehabilitationLogForm,
    RehabilitationProgramForm,
    VaccinationForm,
)
from .models import (
    Allergy,
    EmergencyContact,
    HealthDataShare,
    InsuranceDetail,
    InjuryRecord,
    MedicalClearance,
    MedicalProfile,
    Medication,
    PhysioSessionNote,
    RehabilitationLog,
    RehabilitationProgram,
    Vaccination,
)
from .permissions import can_contribute_to_health_share
from .services import (
    add_shared_physio_note,
    delete_shared_physio_note,
    get_or_create_medical_profile,
    health_access_log_for,
    log_health_access,
    revoke_health_data_share,
    share_health_data,
    shared_profile_sections,
)


@login_required
def medical_profile(request):
    profile = get_or_create_medical_profile(request.user)
    log_health_access(request.user, profile, "health.profile_viewed")
    if request.method == "POST":
        form = MedicalProfileForm(request.POST, instance=profile)
        if form.is_valid():
            form.save()
            log_health_access(request.user, profile, "health.profile_updated")
            messages.success(request, "Medical profile updated.")
            return redirect("health:medical_profile")
    else:
        form = MedicalProfileForm(instance=profile)
    injuries = profile.injury_records.all()
    shares = profile.data_shares.select_related("recipient")
    scope_labels = {
        share.pk: [
            key.replace("_", " ").title()
            for key, allowed in (share.data_scope or {}).items()
            if allowed
        ]
        for share in shares
    }
    return render(
        request,
        "health/medicalprofile_form.html",
        {
            "medicalprofile": profile,
            "form": form,
            "injuries": injuries,
            "shares": shares,
            "scope_labels": scope_labels,
            "injury_form": InjuryRecordForm(),
            "share_form": HealthDataShareForm(exclude_user=request.user),
        },
    )


@login_required
def injury_create(request):
    profile = get_or_create_medical_profile(request.user)
    if request.method == "POST":
        form = InjuryRecordForm(request.POST)
        if form.is_valid():
            injury = form.save(commit=False)
            injury.medical_profile = profile
            injury.save()
            log_health_access(request.user, injury, "health.injury_created")
            messages.success(request, "Injury record added.")
    return redirect("health:medical_profile")


@login_required
def injury_update(request, pk):
    profile = get_or_create_medical_profile(request.user)
    injury = get_object_or_404(InjuryRecord, pk=pk, medical_profile=profile)
    if request.method == "POST":
        form = InjuryRecordForm(request.POST, instance=injury)
        if form.is_valid():
            form.save()
            log_health_access(request.user, injury, "health.injury_updated")
            messages.success(request, "Injury record updated.")
            return redirect("health:medical_profile")
    else:
        form = InjuryRecordForm(instance=injury)
    return render(request, "health/injuryrecord_form.html", {"form": form, "injury": injury})


@login_required
@require_POST
def injury_delete(request, pk):
    profile = get_or_create_medical_profile(request.user)
    injury = get_object_or_404(InjuryRecord, pk=pk, medical_profile=profile)
    log_health_access(request.user, injury, "health.injury_deleted", {"injury_id": injury.pk})
    injury.delete()
    messages.success(request, "Injury record deleted.")
    return redirect("health:medical_profile")


@login_required
def health_share_create(request):
    profile = get_or_create_medical_profile(request.user)
    if request.method == "POST":
        form = HealthDataShareForm(request.POST, exclude_user=request.user)
        if form.is_valid():
            from privacy.models import ConsentRecord, PrivacySetting

            setting, _ = PrivacySetting.objects.get_or_create(user=request.user)
            if not setting.allow_health_data_sharing:
                messages.error(
                    request,
                    "Health data sharing is turned off in your privacy settings. "
                    "Enable it before sharing medical information.",
                )
                return redirect("health:medical_profile")
            share = share_health_data(
                profile,
                form.cleaned_data["recipient"],
                form.cleaned_data["purpose"],
                granted_on=form.cleaned_data.get("granted_on"),
                expires_on=form.cleaned_data.get("expires_on"),
                data_scope=form.scope_dict(),
                emergency_access=form.cleaned_data.get("emergency_access", False),
            )
            ConsentRecord.objects.create(
                user=request.user,
                consent_type="health_data_share",
                is_granted=True,
                version="1.0",
            )
            from notifications.services import send_notification

            send_notification(
                share.recipient,
                "system",
                f"{request.user.username} shared health data with you",
                body=f"Purpose: {share.purpose}. You can view it under Shared health data.",
                url="/health/shares/shared/",
                content_object=share,
            )
            messages.success(request, "Health data shared.")
        else:
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f"{form.fields[field].label if field in form.fields else field}: {error}")
    return redirect("health:medical_profile")


@login_required
def shared_list(request):
    """Health data other users have shared with the signed-in user."""
    shares = (
        HealthDataShare.objects.filter(recipient=request.user)
        .select_related("medical_profile__profile__user")
        .order_by("-granted_on")
    )
    q = request.GET.get("q", "").strip()
    if q:
        shares = shares.filter(
            Q(medical_profile__profile__user__username__icontains=q)
            | Q(purpose__icontains=q)
        )
    active = [share for share in shares if share.is_current]
    return render(
        request,
        "health/shared_list.html",
        {"shares": active, "past_shares": [s for s in shares if not s.is_current]},
    )


@login_required
def shared_detail(request, pk):
    """View one shared medical profile, limited to the granted data scope."""
    share = get_object_or_404(
        HealthDataShare.objects.select_related(
            "medical_profile__profile__user", "recipient"
        ),
        pk=pk,
        recipient=request.user,
    )
    if not share.is_current:
        messages.error(request, "This share is no longer active.")
        return redirect("health:shared_list")
    sections = shared_profile_sections(share)
    if share.access_level == HealthDataShare.AccessLevel.CONTRIBUTE and "physio_session_notes" not in sections:
        sections["physio_session_notes"] = (
            share.medical_profile.physio_session_notes.all()
        )
    can_contribute = can_contribute_to_health_share(request.user, share)
    log_health_access(
        request.user, share, "health.shared_viewed",
        {"purpose": share.purpose},
    )
    return render(
        request,
        "health/shared_detail.html",
        {
            "share": share,
            **sections,
            "can_contribute": can_contribute,
            "note_form": PhysioSessionNoteForm(),
        },
    )


@login_required
@require_http_methods(["GET", "POST"])
def shared_note_create(request, pk):
    """Recipient contributes a physio session note to a shared record."""
    share = get_object_or_404(
        HealthDataShare.objects.select_related(
            "medical_profile__profile__user", "recipient"
        ),
        pk=pk,
        recipient=request.user,
    )
    if not share.is_current:
        messages.error(request, "This share is no longer active.")
        return redirect("health:shared_list")
    if not can_contribute_to_health_share(request.user, share):
        messages.error(request, "You do not have contribute access to this share.")
        return redirect("health:shared_detail", pk=share.pk)
    if request.method == "POST":
        form = PhysioSessionNoteForm(request.POST)
        if form.is_valid():
            add_shared_physio_note(
                share,
                author=request.user,
                session_on=form.cleaned_data["session_on"],
                notes=form.cleaned_data["notes"],
            )
            messages.success(request, "Session note added to the shared record.")
            return redirect("health:shared_detail", pk=share.pk)
    else:
        form = PhysioSessionNoteForm()
    sections = shared_profile_sections(share)
    return render(
        request,
        "health/shared_detail.html",
        {
            "share": share,
            **sections,
            "can_contribute": True,
            "note_form": form,
        },
    )


@login_required
@require_POST
def shared_note_delete(request, pk, note_pk):
    share = get_object_or_404(
        HealthDataShare.objects.select_related(
            "medical_profile__profile__user", "recipient"
        ),
        pk=pk,
        recipient=request.user,
    )
    note = get_object_or_404(
        PhysioSessionNote.objects.select_related("medical_profile__profile__user"),
        pk=note_pk,
        medical_profile=share.medical_profile,
    )
    try:
        delete_shared_physio_note(note, request.user)
    except Exception as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, "Note deleted.")
    return redirect("health:shared_detail", pk=share.pk)


@login_required
def access_log(request):
    """Who has accessed the signed-in user's health data."""
    entries = health_access_log_for(request.user)
    return render(
        request,
        "health/access_log.html",
        {"entries": entries},
    )


@login_required
@require_POST
def health_share_revoke(request, pk):
    profile = get_or_create_medical_profile(request.user)
    share = get_object_or_404(HealthDataShare, pk=pk, medical_profile=profile)
    revoke_health_data_share(share, request.user)
    messages.success(request, "Health data share revoked.")
    return redirect("health:medical_profile")

@login_required
def medicalprofile_list(request):
    profiles = MedicalProfile.objects.filter(
        profile__user=request.user
    ).select_related("profile", "profile__user")
    return render(
        request,
        "health/medicalprofile_list.html",
        {"medicalprofile_list": profiles},
    )


@login_required
def medicalprofile_detail(request):
    medicalprofile = get_or_create_medical_profile(request.user)
    log_health_access(request.user, medicalprofile, "health.profile_viewed")
    return render(
        request,
        "health/medicalprofile_detail.html",
        {
            "medicalprofile": medicalprofile,
            "injuries": medicalprofile.injury_records.all(),
        },
    )


# ── Generic health sub-record CRUD ──────────────────────────────────────────

RECORD_TYPES = {
    "allergy": {
        "model": Allergy,
        "form": AllergyForm,
        "label": "allergy",
        "lookup": "medical_profile",
    },
    "medication": {
        "model": Medication,
        "form": MedicationForm,
        "label": "medication",
        "lookup": "medical_profile",
    },
    "vaccination": {
        "model": Vaccination,
        "form": VaccinationForm,
        "label": "vaccination",
        "lookup": "medical_profile",
    },
    "emergency-contact": {
        "model": EmergencyContact,
        "form": EmergencyContactForm,
        "label": "emergency contact",
        "lookup": "medical_profile",
    },
    "insurance": {
        "model": InsuranceDetail,
        "form": InsuranceDetailForm,
        "label": "insurance detail",
        "lookup": "medical_profile",
    },
    "clearance": {
        "model": MedicalClearance,
        "form": MedicalClearanceForm,
        "label": "medical clearance",
        "lookup": "medical_profile",
    },
    "physio-note": {
        "model": PhysioSessionNote,
        "form": PhysioSessionNoteForm,
        "label": "physio session note",
        "lookup": "medical_profile",
    },
    "rehab-program": {
        "model": RehabilitationProgram,
        "form": RehabilitationProgramForm,
        "label": "rehabilitation program",
        "lookup": "medical_profile",
    },
    "rehab-log": {
        "model": RehabilitationLog,
        "form": RehabilitationLogForm,
        "label": "rehabilitation log",
        "lookup": "program__medical_profile",
    },
}


def _get_record_config(kind):
    config = RECORD_TYPES.get(kind)
    if config is None:
        return None
    return config


def _owned_record_queryset(config, medical_profile):
    lookup = config["lookup"]
    if lookup == "program__medical_profile":
        return config["model"].objects.filter(
            program__medical_profile=medical_profile
        ).select_related("program")
    return config["model"].objects.filter(medical_profile=medical_profile)


@login_required
@require_http_methods(["GET", "POST"])
def health_record_form(request, kind, pk=None):
    config = _get_record_config(kind)
    if config is None:
        return redirect("health:medicalprofile_detail")
    medical_profile = get_or_create_medical_profile(request.user)
    model = config["model"]
    form_class = config["form"]
    record = None

    if pk is not None:
        record = get_object_or_404(_owned_record_queryset(config, medical_profile), pk=pk)

    if request.method == "POST":
        form = form_class(request.POST, instance=record)
        if form.is_valid():
            obj = form.save(commit=False)
            if record is None:
                if config["lookup"] == "program__medical_profile":
                    program = obj.program
                    if program.medical_profile_id != medical_profile.pk:
                        messages.error(request, "Invalid rehabilitation program.")
                        return redirect("health:medicalprofile_detail")
                else:
                    obj.medical_profile = medical_profile
                if model is PhysioSessionNote:
                    obj.author = request.user
            obj.save()
            log_health_access(request.user, obj, "health.record_saved", {"kind": kind})
            messages.success(request, f"{config['label'].capitalize()} saved.")
            return redirect("health:medicalprofile_detail")
    else:
        form = form_class(instance=record)

    if kind == "rehab-log":
        form.fields["program"].queryset = medical_profile.rehabilitation_programs.all()
        if request.method == "GET" and request.GET.get("program"):
            form.fields["program"].initial = request.GET["program"]

    return render(
        request,
        "health/record_form.html",
        {
            "form": form,
            "record": record,
            "kind": kind,
            "kind_label": config["label"],
            "is_edit": record is not None,
        },
    )


@login_required
@require_POST
def health_record_delete(request, kind, pk):
    config = _get_record_config(kind)
    if config is None:
        return redirect("health:medicalprofile_detail")
    medical_profile = get_or_create_medical_profile(request.user)
    record = get_object_or_404(_owned_record_queryset(config, medical_profile), pk=pk)
    log_health_access(request.user, record, "health.record_deleted", {"kind": kind})
    record.delete()
    messages.success(request, f"{config['label'].capitalize()} deleted.")
    return redirect("health:medicalprofile_detail")


@login_required
@require_http_methods(["GET", "POST"])
def health_record_delete_confirm(request, kind, pk):
    config = _get_record_config(kind)
    if config is None:
        return redirect("health:medicalprofile_detail")
    medical_profile = get_or_create_medical_profile(request.user)
    record = get_object_or_404(_owned_record_queryset(config, medical_profile), pk=pk)
    if request.method == "POST":
        log_health_access(request.user, record, "health.record_deleted", {"kind": kind})
        record.delete()
        messages.success(request, f"{config['label'].capitalize()} deleted.")
        return redirect("health:medicalprofile_detail")
    return render(
        request,
        "health/record_confirm_delete.html",
        {"record": record, "kind": kind, "kind_label": config["label"]},
    )


@login_required
@require_http_methods(["GET", "POST"])
def medicalprofile_delete(request):
    medicalprofile = get_object_or_404(
        MedicalProfile.objects.select_related("profile"),
        profile__user=request.user,
    )
    if request.method == "POST":
        log_health_access(request.user, medicalprofile, "health.profile_deleted")
        medicalprofile.delete()
        messages.success(request, "Medical profile and its health records deleted.")
        return redirect("health:medicalprofile_list")
    if request.method != "GET":
        return redirect("health:medicalprofile_list")
    return render(
        request,
        "health/medicalprofile_confirm_delete.html",
        {"medicalprofile": medicalprofile},
    )


@login_required
def health_export(request):
    """Export the signed-in user's complete medical record as JSON.

    Every export is audit-logged via ``log_health_access``.
    """
    import json

    from django.http import JsonResponse

    medical_profile = get_or_create_medical_profile(request.user)
    log_health_access(
        request.user, medical_profile, "health.record_exported",
        {"format": "json"},
    )

    def _date(value):
        return value.isoformat() if value else ""

    data = {
        "exported_at": timezone.now().isoformat(),
        "profile": {
            "blood_type": medical_profile.blood_type,
            "notes": medical_profile.notes,
        },
        "injuries": [
            {
                "title": i.title,
                "body_part": i.body_part,
                "description": i.description,
                "severity": i.get_severity_display(),
                "occurred_on": _date(i.occurred_on),
                "recovered_on": _date(i.recovered_on),
            }
            for i in medical_profile.injury_records.order_by("-occurred_on")
        ],
        "medications": [
            {
                "name": m.name,
                "dosage": m.dosage,
                "frequency": m.frequency,
                "started_on": _date(m.started_on),
                "ended_on": _date(m.ended_on),
                "is_current": m.is_current,
            }
            for m in medical_profile.medications.order_by("name")
        ],
        "vaccinations": [
            {
                "name": v.name,
                "administered_on": _date(v.administered_on),
                "next_due_on": _date(v.next_due_on),
            }
            for v in medical_profile.vaccinations.order_by("-administered_on")
        ],
        "allergies": [
            {
                "substance": a.substance,
                "severity": a.get_severity_display(),
                "notes": a.notes,
            }
            for a in medical_profile.allergies.order_by("substance")
        ],
        "emergency_contacts": [
            {
                "name": c.name,
                "relationship": c.relationship,
                "phone": c.phone,
            }
            for c in medical_profile.emergency_contacts.order_by("name")
        ],
        "insurance": [
            {
                "provider_name": ins.provider_name,
                "medical_scheme": ins.medical_scheme,
                "policy_number": ins.policy_number,
                "member_number": ins.member_number,
            }
            for ins in medical_profile.insurance_details.order_by("provider_name")
        ],
        "medical_clearances": [
            {
                "cleared_for": c.cleared_for,
                "issued_on": _date(c.issued_on),
                "expires_on": _date(c.expires_on),
                "notes": c.notes,
            }
            for c in medical_profile.medical_clearances.order_by("-issued_on")
        ],
        "rehabilitation_programs": [
            {
                "name": p.name,
                "goal": p.goal,
                "status": p.get_status_display(),
                "starts_on": _date(p.starts_on),
                "ends_on": _date(p.ends_on),
            }
            for p in medical_profile.rehabilitation_programs.order_by("-starts_on")
        ],
    }
    response = JsonResponse(data)
    response["Content-Disposition"] = (
        'attachment; filename="sportconnect-health-record.json"'
    )
    return response
