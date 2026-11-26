from django.urls import path

from . import views

app_name = "health"

urlpatterns = [
    path("export/", views.health_export, name="health_export"),
    path("medical-profile/", views.medical_profile, name="medical_profile"),
    path("medical-profiles/", views.medicalprofile_list, name="medicalprofile_list"),
    path("medical-profile/detail/", views.medicalprofile_detail, name="medicalprofile_detail"),
    path("medical-profile/delete/", views.medicalprofile_delete, name="medicalprofile_delete"),
    path("injuries/new/", views.injury_create, name="injury_create"),
    path("injuries/<int:pk>/edit/", views.injury_update, name="injury_update"),
    path("injuries/<int:pk>/delete/", views.injury_delete, name="injury_delete"),
    path("shares/new/", views.health_share_create, name="health_share_create"),
    path("shares/<int:pk>/revoke/", views.health_share_revoke, name="health_share_revoke"),
    path("shares/shared/", views.shared_list, name="shared_list"),
    path("shares/shared/<int:pk>/", views.shared_detail, name="shared_detail"),
    path("shares/shared/<int:pk>/notes/new/", views.shared_note_create, name="shared_note_create"),
    path("shares/shared/<int:pk>/notes/<int:note_pk>/delete/", views.shared_note_delete, name="shared_note_delete"),
    path("access-log/", views.access_log, name="access_log"),
    path("records/<slug:kind>/new/", views.health_record_form, name="health_record_create"),
    path("records/<slug:kind>/<int:pk>/edit/", views.health_record_form, name="health_record_update"),
    path("records/<slug:kind>/<int:pk>/delete/", views.health_record_delete_confirm, name="health_record_delete"),
]
