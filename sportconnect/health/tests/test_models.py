from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase

from health.models import (
    Allergy,
    HealthDataShare,
    HealthProvider,
    MedicalProfile,
    Medication,
    RehabilitationProgram,
)
from health.permissions import can_edit_medical_record, can_view_medical_record
from profiles.models import Profile

User = get_user_model()


class HealthTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="patient1", password="pw")
        self.profile = Profile.objects.get(user=self.user)
        self.medical = MedicalProfile.objects.create(profile=self.profile)

    def test_medical_profile_defaults_private_with_public_id(self):
        self.assertEqual(self.medical.visibility, "private")
        self.assertIsNotNone(self.medical.public_id)

    def test_medical_profile_one_per_profile(self):
        with self.assertRaises(Exception):
            MedicalProfile.objects.create(profile=self.profile)

    def test_allergy_links_to_medical_profile(self):
        allergy = Allergy.objects.create(
            medical_profile=self.medical, substance="Peanuts", severity="severe"
        )
        self.assertEqual(allergy.medical_profile, self.medical)

    def test_medication_current_flag(self):
        med = Medication.objects.create(
            medical_profile=self.medical, name="Vitamin D", is_current=True
        )
        self.assertTrue(med.is_current)

    def test_health_data_share_allows_recipient_view(self):
        coach = User.objects.create_user(username="coachview", password="pw")
        stranger = User.objects.create_user(username="stranger1", password="pw")
        self.assertFalse(can_view_medical_record(coach, self.medical))
        HealthDataShare.objects.create(
            medical_profile=self.medical, recipient=coach, purpose="rehab"
        )
        self.assertTrue(can_view_medical_record(coach, self.medical))
        self.assertFalse(can_view_medical_record(stranger, self.medical))

    def test_owner_can_edit_own_record(self):
        self.assertTrue(can_edit_medical_record(self.user, self.medical))
        other = User.objects.create_user(username="other9", password="pw")
        self.assertFalse(can_edit_medical_record(other, self.medical))

    def test_rehabilitation_program_status(self):
        program = RehabilitationProgram.objects.create(
            medical_profile=self.medical, name="Knee rehab", status="active"
        )
        self.assertEqual(program.status, "active")

    def test_health_provider_type(self):
        provider_user = User.objects.create_user(username="physio1", password="pw")
        provider = HealthProvider.objects.create(
            user=provider_user,
            provider_type=HealthProvider.ProviderType.PHYSIO,
        )
        self.assertEqual(provider.provider_type, "physio")
