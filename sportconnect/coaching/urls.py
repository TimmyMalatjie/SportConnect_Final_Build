from django.urls import path

from . import views

app_name = "coaching"

urlpatterns = [
    path("dashboard/", views.professional_dashboard, name="professional_dashboard"),
    path("relationships/", views.coachingrelationship_list, name="coachingrelationship_list"),
    path("relationships/export/", views.client_roster_export, name="client_roster_export"),
    path("relationships/new/", views.coachingrelationship_create, name="coachingrelationship_create"),
    path("relationships/<int:pk>/", views.coachingrelationship_detail, name="coachingrelationship_detail"),
    path("relationships/<int:pk>/edit/", views.coachingrelationship_update, name="coachingrelationship_update"),
    path("relationships/<int:pk>/pause/", views.coachingrelationship_pause, name="coachingrelationship_pause"),
    path("relationships/<int:pk>/resume/", views.coachingrelationship_resume, name="coachingrelationship_resume"),
    path("relationships/<int:pk>/end/", views.coachingrelationship_end, name="coachingrelationship_end"),
    path("relationships/<int:pk>/notes/new/", views.clientnote_create, name="clientnote_create"),
    path("relationships/<int:pk>/notes/<int:note_id>/edit/", views.clientnote_update, name="clientnote_update"),
    path("relationships/<int:pk>/notes/<int:note_id>/delete/", views.clientnote_delete, name="clientnote_delete"),
    path("relationships/<int:pk>/milestones/new/", views.clientmilestone_create, name="clientmilestone_create"),
    path("relationships/<int:pk>/milestones/<int:mid_id>/edit/", views.clientmilestone_update, name="clientmilestone_update"),
    path("relationships/<int:pk>/milestones/<int:mid_id>/delete/", views.clientmilestone_delete, name="clientmilestone_delete"),
    path("relationships/<int:pk>/milestones/<int:mid_id>/toggle/", views.clientmilestone_toggle, name="clientmilestone_toggle"),
    path("relationships/<int:pk>/plans/assign/", views.trainingplanassignment_create, name="trainingplanassignment_create"),
    path("relationships/<int:pk>/plans/<int:aid_id>/edit/", views.trainingplanassignment_update, name="trainingplanassignment_update"),
    path("relationships/<int:pk>/plans/<int:aid_id>/remove/", views.trainingplanassignment_remove, name="trainingplanassignment_remove"),
]
