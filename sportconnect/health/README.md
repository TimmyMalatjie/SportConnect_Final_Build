Owns restricted medical and rehabilitation records: MedicalProfile, Allergy,
Medication, Vaccination, InjuryRecord, PhysioSessionNote,
RehabilitationProgram, RehabilitationLog, MedicalClearance,
EmergencyContact, InsuranceDetail, HealthProvider and HealthDataShare.
Every record defaults to visibility=private and exposes a public_id UUID for
URLs — never the integer pk. Access is governed by permissions.py
(can_view_medical_record / can_edit_medical_record); every access must be
recorded via privacy.services.record_audit_event. Reads from
profiles.Profile, accounts.User and media.MediaAsset.
