
from django.contrib import admin
from .models import (
    Allergy,
    EmergencyContact,
    HealthDataShare,
    HealthProvider,
    InjuryRecord,
    InsuranceDetail,
    MedicalClearance,
    MedicalProfile,
    Medication,
    PhysioSessionNote,
    RehabilitationLog,
    RehabilitationProgram,
    Vaccination,
)


class AllergyInline(admin.TabularInline):
    model = Allergy
    extra = 0


class MedicationInline(admin.TabularInline):
    model = Medication
    extra = 0


class VaccinationInline(admin.TabularInline):
    model = Vaccination
    extra = 0


class InjuryRecordInline(admin.TabularInline):
    model = InjuryRecord
    extra = 0


class EmergencyContactInline(admin.TabularInline):
    model = EmergencyContact
    extra = 0


class InsuranceDetailInline(admin.TabularInline):
    model = InsuranceDetail
    extra = 0


class HealthDataShareInline(admin.TabularInline):
    model = HealthDataShare
    extra = 0


class MedicalClearanceInline(admin.TabularInline):
    model = MedicalClearance
    extra = 0


class PhysioSessionNoteInline(admin.TabularInline):
    model = PhysioSessionNote
    extra = 0


class RehabilitationProgramInline(admin.TabularInline):
    model = RehabilitationProgram
    extra = 0


@admin.register(MedicalProfile)
class MedicalProfileAdmin(admin.ModelAdmin):
    list_display = ["profile", "blood_type", "visibility", "public_id"]
    search_fields = ["profile__user__username", "public_id"]
    readonly_fields = ["public_id", "created_at", "updated_at"]
    inlines = [
        AllergyInline,
        MedicationInline,
        VaccinationInline,
        InjuryRecordInline,
        EmergencyContactInline,
        InsuranceDetailInline,
        HealthDataShareInline,
        MedicalClearanceInline,
        PhysioSessionNoteInline,
        RehabilitationProgramInline,
    ]


@admin.register(Allergy)
class AllergyAdmin(admin.ModelAdmin):
    list_display = ["substance", "medical_profile", "severity"]
    list_filter = ["severity"]
    search_fields = ["substance", "medical_profile__profile__user__username"]


@admin.register(Medication)
class MedicationAdmin(admin.ModelAdmin):
    list_display = ["name", "medical_profile", "is_current", "started_on"]
    list_filter = ["is_current"]
    search_fields = ["name", "medical_profile__profile__user__username"]


@admin.register(Vaccination)
class VaccinationAdmin(admin.ModelAdmin):
    list_display = ["name", "medical_profile", "administered_on", "next_due_on"]
    search_fields = ["name", "medical_profile__profile__user__username"]


@admin.register(InjuryRecord)
class InjuryRecordAdmin(admin.ModelAdmin):
    list_display = ["title", "medical_profile", "severity", "occurred_on"]
    list_filter = ["severity"]
    search_fields = ["title", "body_part"]


@admin.register(PhysioSessionNote)
class PhysioSessionNoteAdmin(admin.ModelAdmin):
    list_display = ["author", "medical_profile", "session_on"]
    search_fields = ["author__username", "notes"]


@admin.register(RehabilitationProgram)
class RehabilitationProgramAdmin(admin.ModelAdmin):
    list_display = ["name", "medical_profile", "status", "starts_on"]
    list_filter = ["status"]
    search_fields = ["name"]


@admin.register(RehabilitationLog)
class RehabilitationLogAdmin(admin.ModelAdmin):
    list_display = ["program", "logged_on"]
    search_fields = ["program__name", "notes"]


@admin.register(MedicalClearance)
class MedicalClearanceAdmin(admin.ModelAdmin):
    list_display = ["cleared_for", "medical_profile", "issued_on", "expires_on"]
    search_fields = ["cleared_for", "medical_profile__profile__user__username"]


@admin.register(EmergencyContact)
class EmergencyContactAdmin(admin.ModelAdmin):
    list_display = ["name", "medical_profile", "relationship", "phone"]
    search_fields = ["name", "phone"]


@admin.register(InsuranceDetail)
class InsuranceDetailAdmin(admin.ModelAdmin):
    list_display = ["provider_name", "medical_scheme", "medical_profile"]
    search_fields = ["provider_name", "policy_number"]


@admin.register(HealthProvider)
class HealthProviderAdmin(admin.ModelAdmin):
    list_display = ["user", "provider_type", "practice_name", "is_verified"]
    list_filter = ["provider_type", "is_verified"]
    search_fields = ["user__username", "practice_name"]


@admin.register(HealthDataShare)
class HealthDataShareAdmin(admin.ModelAdmin):
    list_display = ["medical_profile", "recipient", "purpose", "is_active"]
    list_filter = ["is_active"]
    search_fields = ["recipient__username", "purpose"]