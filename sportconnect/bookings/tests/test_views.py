from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from analytics.models import ConversionEvent
from bookings.models import Booking, Service

User = get_user_model()


class BookingViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("alice", password="pw-12345-test")
        cls.other = User.objects.create_user("bob", password="pw-12345-test")
        cls.service = Service.objects.create(
            owner=cls.user, name="Sprint Session", duration_minutes=60
        )
        cls.booking = Booking.objects.create(
            owner=cls.user,
            service=cls.service,
            starts_at=timezone.now() + timedelta(days=1),
        )
        cls.detail_url = reverse("bookings:booking_detail", kwargs={"pk": cls.booking.pk})

    def test_detail_requires_login(self):
        response = self.client.get(self.detail_url)
        self.assertRedirects(
            response,
            f"{reverse('accounts:login')}?next={self.detail_url}",
            fetch_redirect_response=False,
        )

    def test_owner_can_view_own_booking(self):
        self.client.force_login(self.user)
        response = self.client.get(self.detail_url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "bookings/booking_detail.html")

    def test_other_user_booking_returns_404(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.detail_url).status_code, 404)

    def test_list_shows_only_own_bookings(self):
        provider_booking = Booking.objects.create(
            owner=self.other,
            service=self.service,
            starts_at=timezone.now() + timedelta(days=2),
        )
        self.client.force_login(self.user)
        response = self.client.get(reverse("bookings:booking_list"))
        self.assertEqual(
            set(response.context["booking_list"]),
            {self.booking, provider_booking},
        )

    def test_create_sets_owner_to_logged_in_user(self):
        other_service = Service.objects.create(
            owner=self.other, name="Other Service", duration_minutes=60
        )
        self.client.force_login(self.user)
        response = self.client.post(reverse("bookings:booking_create"), {
            "service": other_service.pk,
            "starts_at": "2099-06-01 09:00",
            "session_mode": "in_person",
            "notes": "",
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Booking.objects.filter(owner=self.user).count(), 2)
        conversion = ConversionEvent.objects.get(kind=ConversionEvent.Kind.BOOKING)
        self.assertEqual(conversion.owner, self.other)
        self.assertEqual(conversion.user, self.user)

    def test_owner_can_update_pending_booking(self):
        other_service = Service.objects.create(
            owner=self.other, name="Other Service", duration_minutes=60
        )
        booking = Booking.objects.create(
            owner=self.user,
            service=other_service,
            starts_at=timezone.now() + timedelta(days=4),
        )
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("bookings:booking_update", kwargs={"pk": booking.pk}),
            {
                "service": other_service.pk,
                "starts_at": "2099-06-02 09:00",
                "session_mode": "online",
                "notes": "Updated note",
            },
        )
        self.assertRedirects(
            response,
            reverse("bookings:booking_detail", kwargs={"pk": booking.pk}),
        )
        booking.refresh_from_db()
        self.assertEqual(booking.session_mode, Booking.SessionMode.ONLINE)
        self.assertEqual(booking.notes, "Updated note")

    def test_service_owner_can_confirm_but_customer_cannot(self):
        provider = User.objects.create_user("provider", password="pw-12345-test")
        service = Service.objects.create(
            owner=provider, name="Coaching", duration_minutes=45
        )
        booking = Booking.objects.create(
            owner=self.other,
            service=service,
            starts_at=timezone.now() + timedelta(days=3),
        )

        self.client.force_login(self.other)
        denied = self.client.post(
            reverse("bookings:booking_confirm", kwargs={"pk": booking.pk})
        )
        self.assertEqual(denied.status_code, 404)

        self.client.force_login(provider)
        get_response = self.client.get(
            reverse("bookings:booking_confirm", kwargs={"pk": booking.pk})
        )
        self.assertEqual(get_response.status_code, 405)
        response = self.client.post(
            reverse("bookings:booking_confirm", kwargs={"pk": booking.pk})
        )
        self.assertRedirects(
            response,
            reverse("bookings:booking_detail", kwargs={"pk": booking.pk}),
        )
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.CONFIRMED)

    def test_anonymous_create_redirects_to_login(self):
        response = self.client.get(reverse("bookings:booking_create"))
        self.assertRedirects(
            response,
            f"{reverse('accounts:login')}?next={reverse('bookings:booking_create')}",
            fetch_redirect_response=False,
        )


class ServiceCrudViewTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("service_owner", password="pw")
        self.other_user = User.objects.create_user("service_other", password="pw")
        self.service = Service.objects.create(
            owner=self.owner,
            name="Running consultation",
            description="One-to-one session",
            duration_minutes=45,
        )

    def test_owner_can_create_update_and_delete_service(self):
        self.client.force_login(self.owner)
        create_response = self.client.post(
            reverse("bookings:service_create"),
            {
                "name": "Strength session",
                "description": "Strength coaching",
                "duration_minutes": 60,
            },
        )
        self.assertRedirects(
            create_response, reverse("bookings:service_list")
        )
        created = Service.objects.get(name="Strength session")

        update_response = self.client.post(
            reverse("bookings:service_update", kwargs={"pk": created.pk}),
            {
                "name": "Strength coaching",
                "description": "Updated session",
                "duration_minutes": 75,
            },
        )
        self.assertRedirects(
            update_response, reverse("bookings:service_list")
        )
        created.refresh_from_db()
        self.assertEqual(created.duration_minutes, 75)

        delete_url = reverse(
            "bookings:service_delete", kwargs={"pk": created.pk}
        )
        self.assertEqual(self.client.get(delete_url).status_code, 200)
        delete_response = self.client.post(delete_url)
        self.assertRedirects(delete_response, reverse("bookings:service_list"))
        self.assertFalse(Service.objects.filter(pk=created.pk).exists())

    def test_service_with_bookings_cannot_be_deleted(self):
        Booking.objects.create(
            owner=self.other_user,
            service=self.service,
            starts_at=timezone.now() + timedelta(days=1),
        )
        self.client.force_login(self.owner)
        delete_url = reverse(
            "bookings:service_delete", kwargs={"pk": self.service.pk}
        )

        response = self.client.post(delete_url)

        self.assertRedirects(response, reverse("bookings:service_list"))
        self.assertTrue(Service.objects.filter(pk=self.service.pk).exists())
        self.assertEqual(len(list(response.wsgi_request._messages)), 1)

    def test_other_user_cannot_manage_service(self):
        self.client.force_login(self.other_user)

        edit_response = self.client.get(
            reverse("bookings:service_update", kwargs={"pk": self.service.pk})
        )
        delete_response = self.client.post(
            reverse("bookings:service_delete", kwargs={"pk": self.service.pk})
        )

        self.assertEqual(edit_response.status_code, 404)
        self.assertEqual(delete_response.status_code, 404)
        self.assertTrue(Service.objects.filter(pk=self.service.pk).exists())


class BookingWorkflowViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.client_user = User.objects.create_user("wf_client", password="pw")
        cls.provider = User.objects.create_user("wf_provider", password="pw")
        cls.service = Service.objects.create(
            owner=cls.provider, name="Physio session", duration_minutes=30
        )

    def _confirmed_booking(self):
        return Booking.objects.create(
            owner=self.client_user,
            service=self.service,
            status=Booking.Status.CONFIRMED,
            starts_at=timezone.now() + timedelta(days=3),
        )

    def test_availability_slots_returns_json(self):
        self.client.force_login(self.client_user)
        future = (timezone.now() + timedelta(days=10)).date().isoformat()
        response = self.client.get(
            reverse("bookings:availability_slots"),
            {"service": self.service.pk, "date": future},
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("slots", response.json())

    def test_availability_slots_rejects_bad_date(self):
        self.client.force_login(self.client_user)
        response = self.client.get(
            reverse("bookings:availability_slots"),
            {"service": self.service.pk, "date": "not-a-date"},
        )
        self.assertEqual(response.status_code, 400)

    def test_cancel_stores_reason(self):
        booking = self._confirmed_booking()
        self.client.force_login(self.client_user)
        response = self.client.post(
            reverse("bookings:booking_cancel", kwargs={"pk": booking.pk}),
            {"reason": "Schedule clash"},
        )
        self.assertRedirects(
            response, reverse("bookings:booking_detail", kwargs={"pk": booking.pk})
        )
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.CANCELLED)
        self.assertEqual(booking.cancellation_reason, "Schedule clash")

    def test_reschedule_confirmed_booking(self):
        booking = self._confirmed_booking()
        self.client.force_login(self.client_user)
        new_start = timezone.now() + timedelta(days=5)
        local_start = timezone.localtime(new_start)
        response = self.client.post(
            reverse("bookings:booking_reschedule", kwargs={"pk": booking.pk}),
            {
                "starts_at": local_start.strftime("%Y-%m-%dT%H:%M"),
                "session_mode": "online",
                "notes": "",
            },
        )
        self.assertRedirects(
            response, reverse("bookings:booking_detail", kwargs={"pk": booking.pk})
        )
        booking.refresh_from_db()
        self.assertAlmostEqual(
            booking.starts_at.timestamp(), new_start.timestamp(), delta=120
        )

    def test_reschedule_rejected_for_pending_booking(self):
        booking = Booking.objects.create(
            owner=self.client_user,
            service=self.service,
            status=Booking.Status.PENDING,
            starts_at=timezone.now() + timedelta(days=3),
        )
        self.client.force_login(self.client_user)
        response = self.client.post(
            reverse("bookings:booking_reschedule", kwargs={"pk": booking.pk}),
            {
                "starts_at": (timezone.now() + timedelta(days=6)).strftime(
                    "%Y-%m-%dT%H:%M"
                ),
                "session_mode": "in_person",
                "notes": "",
            },
        )
        self.assertRedirects(
            response, reverse("bookings:booking_detail", kwargs={"pk": booking.pk})
        )
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.PENDING)

    def test_ics_download_for_participant(self):
        booking = self._confirmed_booking()
        self.client.force_login(self.client_user)
        response = self.client.get(
            reverse("bookings:booking_ics", kwargs={"pk": booking.pk})
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/calendar", response["Content-Type"])
        self.assertIn("BEGIN:VCALENDAR", response.content.decode())
        self.assertIn("Physio session", response.content.decode())

    def test_ics_denied_for_stranger(self):
        booking = self._confirmed_booking()
        stranger = User.objects.create_user("wf_stranger", password="pw")
        self.client.force_login(stranger)
        self.assertEqual(
            self.client.get(
                reverse("bookings:booking_ics", kwargs={"pk": booking.pk})
            ).status_code,
            404,
        )
