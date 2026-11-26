from django.urls import path

from . import views

app_name = "bookings"

urlpatterns = [
    # Bookings
    path("bookings/", views.BookingListView.as_view(), name="booking_list"),
    path("provider-bookings/", views.ProviderBookingsView.as_view(), name="provider_bookings"),
    path("bookings/new/", views.BookingCreateView.as_view(), name="booking_create"),
    path("bookings/<int:pk>/", views.booking_detail, name="booking_detail"),
    path("bookings/<int:pk>/edit/", views.BookingUpdateView.as_view(), name="booking_update"),
    path("bookings/<int:pk>/confirm/", views.booking_confirm, name="booking_confirm"),
    path("bookings/<int:pk>/cancel/", views.booking_cancel, name="booking_cancel"),
    path("bookings/<int:pk>/complete/", views.booking_complete, name="booking_complete"),
    path("bookings/<int:pk>/no-show/", views.booking_no_show, name="booking_no_show"),
    path("bookings/<int:pk>/reschedule/", views.booking_reschedule, name="booking_reschedule"),
    path("bookings/<int:pk>/calendar/", views.booking_ics, name="booking_ics"),
    # Services
    path("services/", views.ServiceListView.as_view(), name="service_list"),
    path("services/new/", views.ServiceCreateView.as_view(), name="service_create"),
    path("services/<int:pk>/edit/", views.ServiceUpdateView.as_view(), name="service_update"),
    path("services/<int:pk>/delete/", views.ServiceDeleteView.as_view(), name="service_delete"),
    # Service packages
    path("packages/", views.ServicePackageListView.as_view(), name="servicepackage_list"),
    path("packages/mine/", views.PackagePurchaseListView.as_view(), name="packagepurchase_list"),
    path("packages/<int:pk>/purchase/", views.servicepackage_purchase, name="servicepackage_purchase"),
    path("packages/new/", views.ServicePackageCreateView.as_view(), name="servicepackage_create"),
    path("packages/<int:pk>/edit/", views.ServicePackageUpdateView.as_view(), name="servicepackage_update"),
    path("packages/<int:pk>/delete/", views.ServicePackageDeleteView.as_view(), name="servicepackage_delete"),
    # Availability
    path("calendar/<int:user_id>/", views.availability_calendar, name="availability_calendar"),
    path("availability/", views.AvailabilityRuleListView.as_view(), name="availabilityrule_list"),
    path("availability/slots/", views.availability_slots, name="availability_slots"),
    path("availability/rules/new/", views.availabilityrule_create, name="availabilityrule_create"),
    path("availability/rules/<int:pk>/delete/", views.availabilityrule_delete, name="availabilityrule_delete"),
    path("availability/exceptions/new/", views.availabilityexception_create, name="availabilityexception_create"),
    path("availability/exceptions/<int:pk>/delete/", views.availabilityexception_delete, name="availabilityexception_delete"),
]
