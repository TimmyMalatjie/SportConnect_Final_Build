from django.urls import path

from . import views

app_name = "verification"

urlpatterns = [
    path("requests/", views.verificationrequest_list, name="verificationrequest_list"),
    path("requests/new/", views.verificationrequest_create, name="verificationrequest_create"),
    path("requests/<uuid:public_id>/", views.verificationrequest_detail, name="verificationrequest_detail"),
    path("requests/<uuid:public_id>/edit/", views.verificationrequest_update, name="verificationrequest_update"),
    path("requests/<uuid:public_id>/delete/", views.verificationrequest_delete, name="verificationrequest_delete"),
    path("documents/<uuid:public_id>/download/", views.verification_document_download, name="verificationdocument_download"),
    path("queue/", views.verification_queue, name="verification_queue"),
    path("requests/<uuid:public_id>/review/", views.verification_review, name="verification_review"),
]
