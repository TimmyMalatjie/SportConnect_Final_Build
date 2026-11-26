from django.urls import path

from . import views

app_name = "moderation"

urlpatterns = [
    path("guidelines/", views.guidelines, name="guidelines"),
    path("safety/", views.safety_center, name="safety_center"),
    path("reports/", views.report_list, name="report_list"),
    path("queue/", views.report_queue, name="report_queue"),
    path("reports/new/", views.report_create, name="report_create"),
    path("cases/", views.moderationcase_list, name="moderationcase_list"),
    path("cases/open/", views.moderation_case_open, name="moderation_case_open"),
    path("cases/<int:pk>/", views.moderationcase_detail, name="moderationcase_detail"),
    path("cases/<int:pk>/action/", views.moderation_case_action, name="moderation_case_action"),
    path("cases/<int:pk>/resolve/", views.moderation_case_resolve, name="moderation_case_resolve"),
    path("cases/<int:pk>/dismiss/", views.moderation_case_dismiss, name="moderation_case_dismiss"),
    path("cases/<int:case_id>/appeal/", views.appeal_create, name="appeal_create"),
    path("appeals/", views.appeal_list, name="appeal_list"),
    path("appeals/<int:pk>/review/", views.appeal_review, name="appeal_review"),
    path("suspensions/", views.suspension_list, name="suspension_list"),
    path("suspensions/new/", views.suspension_create, name="suspension_create"),
    path("suspensions/<int:pk>/lift/", views.suspension_lift, name="suspension_lift"),
]
