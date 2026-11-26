from django.urls import path

from . import views

app_name = "privacy"

urlpatterns = [
    path("settings/", views.privacysetting_list, name="privacysetting_list"),
    path("settings/edit/", views.privacysetting_update, name="privacysetting_update"),
    path("settings/detail/", views.privacysetting_detail, name="privacysetting_detail"),
    path("export-requests/", views.dataexportrequest_list, name="dataexportrequest_list"),
    path("export-requests/new/", views.dataexport_create, name="dataexport_create"),
    path("export-requests/<int:pk>/download/", views.dataexport_download, name="dataexport_download"),
    path("deletion-requests/", views.datadeletionrequest_list, name="datadeletionrequest_list"),
    path("deletion-requests/new/", views.datadeletionrequest_create, name="datadeletionrequest_create"),
    path("legal/", views.legaldocument_list, name="legaldocument_list"),
    path("legal/<slug:slug>/", views.legaldocument_detail, name="legaldocument_detail"),
    path("legal/<slug:slug>/accept/", views.legal_accept, name="legal_accept"),
    path("consents/", views.consentrecord_list, name="consentrecord_list"),
    path("consents/new/", views.consentrecord_create, name="consentrecord_create"),
    path("consents/<int:pk>/revoke/", views.consentrecord_revoke, name="consentrecord_revoke"),
]
