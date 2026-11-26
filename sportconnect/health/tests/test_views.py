from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from health.models import HealthDataShare, InjuryRecord, MedicalProfile
from profiles.models import Profile


User = get_user_model()


class MedicalProfileViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="health_owner", password="pw")
        self.profile = Profile.objects.get(user=self.user)
        self.medicalprofile = MedicalProfile.objects.create(
            profile=self.profile,
            blood_type="O+",
            notes="Private note",
        )
        self.injury = InjuryRecord.objects.create(
            medical_profile=self.medicalprofile,
            title="Ankle sprain",
            body_part="Ankle",
        )
        self.client.force_login(self.user)

    def test_list_renders_owned_profile_actions(self):
        response = self.client.get(reverse("health:medicalprofile_list"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse("health:medicalprofile_detail"))
        self.assertContains(response, reverse("health:medical_profile"))
        self.assertContains(response, reverse("health:medicalprofile_delete"))
        self.assertContains(response, "O+")

    def test_detail_shows_profile_fields_and_injury_records(self):
        response = self.client.get(reverse("health:medicalprofile_detail"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "O+")
        self.assertContains(response, "Private note")
        self.assertContains(response, self.injury.title)

    def test_delete_requires_confirmation_and_does_not_recreate_profile(self):
        delete_url = reverse("health:medicalprofile_delete")

        confirmation = self.client.get(delete_url)
        self.assertEqual(confirmation.status_code, 200)
        self.assertContains(confirmation, "permanently delete")

        response = self.client.post(delete_url)
        self.assertRedirects(response, reverse("health:medicalprofile_list"))
        self.assertFalse(MedicalProfile.objects.filter(pk=self.medicalprofile.pk).exists())
        self.assertFalse(InjuryRecord.objects.filter(pk=self.injury.pk).exists())

        listing = self.client.get(reverse("health:medicalprofile_list"))
        self.assertContains(listing, "No medical profile yet.")
        self.assertFalse(MedicalProfile.objects.filter(profile=self.profile).exists())

    def test_user_cannot_view_or_delete_another_users_medical_profile(self):
        other_user = User.objects.create_user(username="other_health", password="pw")
        other_profile = Profile.objects.get(user=other_user)
        other_medicalprofile = MedicalProfile.objects.create(profile=other_profile)
        self.client.force_login(other_user)

        listing = self.client.get(reverse("health:medicalprofile_list"))
        detail_response = self.client.get(reverse("health:medicalprofile_detail"))
        delete_response = self.client.post(reverse("health:medicalprofile_delete"))

        self.assertNotContains(listing, self.medicalprofile.notes)
        self.assertEqual(
            detail_response.context["medicalprofile"], other_medicalprofile
        )
        self.assertRedirects(delete_response, reverse("health:medicalprofile_list"))
        self.assertTrue(MedicalProfile.objects.filter(pk=self.medicalprofile.pk).exists())
        self.assertFalse(
            MedicalProfile.objects.filter(pk=other_medicalprofile.pk).exists()
        )


class HealthSharingViewTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="share_owner", password="pw")
        self.recipient = User.objects.create_user(username="share_recipient", password="pw")
        self.owner_profile = Profile.objects.get(user=self.owner)
        self.medicalprofile = MedicalProfile.objects.create(profile=self.owner_profile)
        self.share = HealthDataShare.objects.create(
            medical_profile=self.medicalprofile,
            recipient=self.recipient,
            purpose="Coach review",
            data_scope={"injuries": True},
        )

    def test_shared_list_shows_only_shares_for_current_user(self):
        self.client.force_login(self.recipient)
        response = self.client.get(reverse("health:shared_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Coach review")

        self.client.force_login(self.owner)
        own = self.client.get(reverse("health:shared_list"))
        self.assertNotContains(own, "Coach review")

    def test_shared_detail_renders_only_granted_sections(self):
        from health.models import InjuryRecord, Medication

        InjuryRecord.objects.create(
            medical_profile=self.medicalprofile,
            title="ACL tear",
            severity="severe",
        )
        Medication.objects.create(
            medical_profile=self.medicalprofile, name="Ventolin", dosage="1 puff"
        )
        self.client.force_login(self.recipient)
        response = self.client.get(
            reverse("health:shared_detail", kwargs={"pk": self.share.pk})
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Ventolin")
        self.assertContains(response, "ACL tear")
        self.assertNotContains(response, "Medications")

    def test_revoked_share_is_not_accessible(self):
        self.share.is_active = False
        self.share.save(update_fields=["is_active"])
        self.client.force_login(self.recipient)
        response = self.client.get(
            reverse("health:shared_detail", kwargs={"pk": self.share.pk})
        )
        self.assertRedirects(response, reverse("health:shared_list"))

    def test_recipient_cannot_view_share_addressed_to_someone_else(self):
        stranger = User.objects.create_user(username="share_stranger", password="pw")
        self.client.force_login(stranger)
        response = self.client.get(
            reverse("health:shared_detail", kwargs={"pk": self.share.pk})
        )
        self.assertEqual(response.status_code, 404)

    def test_access_log_records_recipient_views(self):
        self.client.force_login(self.recipient)
        self.client.get(
            reverse("health:shared_detail", kwargs={"pk": self.share.pk})
        )
        self.client.force_login(self.owner)
        response = self.client.get(reverse("health:access_log"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "share_recipient")
        self.assertContains(response, "shared_viewed")

    def test_share_create_blocked_when_privacy_setting_disabled(self):
        from privacy.models import PrivacySetting

        PrivacySetting.objects.create(user=self.owner, allow_health_data_sharing=False)
        self.client.force_login(self.owner)
        response = self.client.post(
            reverse("health:health_share_create"),
            {
                "recipient": self.recipient.pk,
                "purpose": "Checkup",
                "granted_on": "2026-01-01",
                "consent_confirmed": "on",
                "scope_profile": "on",
            },
        )
        self.assertRedirects(response, reverse("health:medical_profile"))
        self.assertFalse(
            HealthDataShare.objects.filter(
                medical_profile=self.medicalprofile, recipient=self.recipient,
                purpose="Checkup",
            ).exists()
        )

    def test_share_create_requires_consent_and_records_consent(self):
        from privacy.models import ConsentRecord, PrivacySetting

        PrivacySetting.objects.create(user=self.owner, allow_health_data_sharing=True)
        self.client.force_login(self.owner)
        no_consent = self.client.post(
            reverse("health:health_share_create"),
            {
                "recipient": self.recipient.pk,
                "purpose": "Checkup",
                "granted_on": "2026-01-01",
                "scope_profile": "on",
            },
        )
        self.assertFalse(
            HealthDataShare.objects.filter(purpose="Checkup").exists()
        )

        response = self.client.post(
            reverse("health:health_share_create"),
            {
                "recipient": self.recipient.pk,
                "purpose": "Checkup",
                "granted_on": "2026-01-01",
                "consent_confirmed": "on",
                "scope_profile": "on",
                "scope_injuries": "on",
            },
        )
        self.assertRedirects(response, reverse("health:medical_profile"))
        share = HealthDataShare.objects.get(purpose="Checkup")
        self.assertEqual(share.data_scope["injuries"], True)
        self.assertTrue(
            ConsentRecord.objects.filter(
                user=self.owner, consent_type="health_data_share", is_granted=True
            ).exists()
        )
