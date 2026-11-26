from datetime import timedelta

from django.contrib.auth import get_user_model
from django.utils import timezone

from bookings.models import Booking, Service
from profiles.models import Profile

User = get_user_model()


def make_user(username="alice", role=None):
    user = User.objects.create_user(username, password="pw-12345-test")
    if role:
        user.signup_role = role
        user.save(update_fields=["signup_role"])
    return user


def make_service(owner, name="Sprint Session"):
    return Service.objects.create(owner=owner, name=name, duration_minutes=60)


def make_booking(owner, service, days_ahead=1, status=Booking.Status.PENDING):
    return Booking.objects.create(
        owner=owner,
        service=service,
        starts_at=timezone.now() + timedelta(days=days_ahead),
        status=status,
    )
