from django.urls import path

from . import views

app_name = "athletes"

urlpatterns = [
    path("dashboard/", views.integrated_dashboard, name="dashboard"),
    path("goals/", views.goal_list, name="goal_list"),
    path("goals/new/", views.goal_create, name="goal_create"),
    path("goals/<int:pk>/edit/", views.goal_update, name="goal_update"),
    path("goals/<int:pk>/delete/", views.goal_delete, name="goal_delete"),
    path("goals/<int:goal_pk>/milestones/new/", views.goalmilestone_create, name="goalmilestone_create"),
    path("milestones/<int:pk>/toggle/", views.goalmilestone_toggle, name="goalmilestone_toggle"),
    path("milestones/<int:pk>/delete/", views.goalmilestone_delete, name="goalmilestone_delete"),
    path("records/", views.personalrecord_list, name="personalrecord_list"),
    path("records/new/", views.personalrecord_create, name="personalrecord_create"),
    path("records/<int:pk>/edit/", views.personalrecord_update, name="personalrecord_update"),
    path("records/<int:pk>/delete/", views.personalrecord_delete, name="personalrecord_delete"),
    path("metrics/", views.performancemetric_list, name="performancemetric_list"),
    path("metrics/new/", views.performancemetric_create, name="performancemetric_create"),
    path("metrics/<int:pk>/edit/", views.performancemetric_update, name="performancemetric_update"),
    path("metrics/<int:pk>/delete/", views.performancemetric_delete, name="performancemetric_delete"),
    path("training-load/", views.trainingloadsnapshot_list, name="trainingloadsnapshot_list"),
    path("training-load/new/", views.trainingloadsnapshot_create, name="trainingloadsnapshot_create"),
    path("training-load/<int:pk>/edit/", views.trainingloadsnapshot_update, name="trainingloadsnapshot_update"),
    path("training-load/<int:pk>/delete/", views.trainingloadsnapshot_delete, name="trainingloadsnapshot_delete"),
    path("competitions/", views.competitionentry_list, name="competitionentry_list"),
    path("competitions/new/", views.competitionentry_create, name="competitionentry_create"),
    path("competitions/<int:pk>/edit/", views.competitionentry_update, name="competitionentry_update"),
    path("competitions/<int:pk>/delete/", views.competitionentry_delete, name="competitionentry_delete"),
    path("competitions/<int:entry_pk>/checklist/new/", views.competitionchecklist_create, name="competitionchecklist_create"),
    path("competitions/checklist/<int:pk>/toggle/", views.competitionchecklist_toggle, name="competitionchecklist_toggle"),
    path("competitions/<int:entry_pk>/reflection/", views.competitionreflection_save, name="competitionreflection_save"),
    path("progress/", views.progress_charts, name="progress_charts"),
    path("export/", views.progress_export, name="progress_export"),
    path("measurements/", views.bodymeasurement_list, name="bodymeasurement_list"),
    path("measurements/new/", views.bodymeasurement_create, name="bodymeasurement_create"),
    path("measurements/<int:pk>/", views.bodymeasurement_detail, name="bodymeasurement_detail"),
    path("measurements/<int:pk>/edit/", views.bodymeasurement_update, name="bodymeasurement_update"),
    path("measurements/<int:pk>/delete/", views.bodymeasurement_delete, name="bodymeasurement_delete"),
]
