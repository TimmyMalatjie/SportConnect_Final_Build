from django.urls import path

from . import views

app_name = "jobs"

urlpatterns = [
    path("", views.joblisting_list, name="joblisting_list"),
    path("new/", views.joblisting_create, name="joblisting_create"),
    path("applications/", views.jobapplication_list, name="jobapplication_list"),
    path("applications/<int:pk>/status/", views.application_status, name="application_status"),
    path("applications/<int:pk>/withdraw/", views.application_withdraw, name="application_withdraw"),
    path("applications/<int:application_id>/interviews/new/", views.interview_create, name="interview_create"),
    path("applications/<int:application_id>/references/new/", views.reference_create, name="reference_create"),
    path("interviews/<int:pk>/edit/", views.interview_update, name="interview_update"),
    path("references/<int:pk>/edit/", views.reference_update, name="reference_update"),
    path("alerts/", views.jobalert_list, name="jobalert_list"),
    path("alerts/new/", views.jobalert_create, name="jobalert_create"),
    path("alerts/<int:pk>/edit/", views.jobalert_update, name="jobalert_update"),
    path("alerts/<int:pk>/delete/", views.jobalert_delete, name="jobalert_delete"),
    path("<slug:slug>/edit/", views.joblisting_update, name="joblisting_update"),
    path("<slug:slug>/delete/", views.joblisting_delete, name="joblisting_delete"),
    path("<slug:slug>/", views.joblisting_detail, name="joblisting_detail"),
    path("<slug:slug>/apply/", views.joblisting_apply, name="joblisting_apply"),
]
