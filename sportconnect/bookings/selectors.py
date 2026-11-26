"""Bookings selectors module."""
from typing import Optional
from django.db.models import QuerySet
from bookings.models import Service, ServicePackage, AvailabilityRule, AvailabilityException, Booking


def get_service(pk: int) -> Optional[Service]:
    try:
        return Service.objects.get(pk=pk)
    except Service.DoesNotExist:
        return None


def list_services() -> QuerySet:
    return Service.objects.all().order_by("name")


def list_bookings_for_service(service: Service) -> QuerySet:
    return Booking.objects.filter(service=service).order_by("-starts_at")


def get_service_package(pk: int) -> Optional[ServicePackage]:
    try:
        return ServicePackage.objects.get(pk=pk)
    except ServicePackage.DoesNotExist:
        return None


def list_packages_for_service(service: Service) -> QuerySet:
    return ServicePackage.objects.filter(service=service).order_by("name")


def get_booking(pk: int) -> Optional[Booking]:
    try:
        return Booking.objects.get(pk=pk)
    except Booking.DoesNotExist:
        return None


def list_bookings_by_status(status: str) -> QuerySet:
    return Booking.objects.filter(status=status).order_by("-starts_at")


def bookings_visible_to(user, *, for_provider=False, select_related_fields=("service",)):
    """Bookings queryset scoped to a user's role; staff see everything."""
    qs = Booking.objects.select_related(*select_related_fields)
    if user.is_staff:
        return qs
    if for_provider:
        return qs.for_provider(user)
    return qs.for_participant(user)
