from django.urls import path

from . import views

app_name = "payments"

urlpatterns = [
    path("plans/", views.subscriptionplan_list, name="subscriptionplan_list"),
    path("plans/<int:pk>/subscribe/", views.subscription_subscribe, name="subscriptionplan_subscribe"),
    path("subscriptions/", views.subscription_list, name="subscription_list"),
    path("subscriptions/<int:pk>/cancel/", views.subscription_cancel, name="subscription_cancel"),
    path("payments/", views.payment_list, name="payment_list"),
    path("payouts/", views.payout_list, name="payout_list"),
    path("payments/<uuid:public_id>/", views.payment_detail, name="payment_detail"),
    path("payments/<uuid:public_id>/checkout/", views.payment_checkout, name="payment_checkout"),
    path("payments/<uuid:public_id>/capture/", views.payment_capture, name="payment_capture"),
    path("payments/<uuid:public_id>/refund/", views.payment_refund_request, name="payment_refund_request"),
    path("refunds/", views.refund_list, name="refund_list"),
    path("refunds/<int:pk>/process/", views.refund_process, name="refund_process"),
    path("bookings/<int:booking_id>/pay/", views.booking_payment_create, name="booking_payment_create"),
    path("invoices/", views.invoice_list, name="invoice_list"),
    path("invoices/<uuid:public_id>/", views.invoice_detail, name="invoice_detail"),
    path("invoices/<uuid:public_id>/pay/", views.invoice_pay, name="invoice_pay"),
    path("invoices/<uuid:public_id>/void/", views.invoice_void, name="invoice_void"),
    path("webhooks/", views.payment_webhook_events, name="payment_webhook_events"),
    path("payfast/itn/", views.payfast_itn, name="payfast_itn"),
    path("ozow/itn/", views.ozow_itn, name="ozow_itn"),
]
