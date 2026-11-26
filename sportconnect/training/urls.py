from django.urls import path

from . import views

app_name = "training"

urlpatterns = [
    path("workout-sessions/", views.workoutsession_list, name="workoutsession_list"),
    path("workout-sessions/export/", views.workoutsession_export, name="workoutsession_export"),
    path("workout-sessions/new/", views.workoutsession_create, name="workoutsession_create"),
    path("workout-sessions/<int:pk>/", views.workoutsession_detail, name="workoutsession_detail"),
    path("workout-sessions/<int:pk>/delete/", views.workoutsession_delete, name="workoutsession_delete"),
    path("workout-sessions/<int:pk>/entries/new/", views.workoutentry_create, name="workoutentry_create"),
    path("workout-sessions/<int:pk>/partners/new/", views.workoutpartner_create, name="workoutpartner_create"),
    path("exercises/", views.exercise_list, name="exercise_list"),
    path("exercises/new/", views.exercise_create, name="exercise_create"),
    path("exercises/<slug:slug>/", views.exercise_detail, name="exercise_detail"),
    path("exercises/<slug:slug>/edit/", views.exercise_update, name="exercise_update"),
    path("exercises/<slug:slug>/delete/", views.exercise_delete, name="exercise_delete"),
    path("plans/", views.trainingplan_list, name="trainingplan_list"),
    path("plans/new/", views.trainingplan_create, name="trainingplan_create"),
    path("plans/<int:pk>/", views.trainingplan_detail, name="trainingplan_detail"),
    path("plans/<int:pk>/edit/", views.trainingplan_update, name="trainingplan_update"),
    path("plans/<int:pk>/delete/", views.trainingplan_delete, name="trainingplan_delete"),
    path("plans/<int:pk>/phases/new/", views.trainingphase_create, name="trainingphase_create"),
    path("plans/<int:plan_pk>/phases/<int:phase_id>/edit/", views.trainingphase_update, name="trainingphase_update"),
    path("plans/<int:plan_pk>/phases/<int:phase_id>/delete/", views.trainingphase_delete, name="trainingphase_delete"),
    path("plans/<int:pk>/sessions/new/", views.plannedsession_create, name="plannedsession_create"),
    path("plans/<int:plan_pk>/sessions/<int:session_id>/edit/", views.plannedsession_update, name="plannedsession_update"),
    path("plans/<int:plan_pk>/sessions/<int:session_id>/delete/", views.plannedsession_delete, name="plannedsession_delete"),
    path("plans/<int:plan_pk>/sessions/<int:session_id>/exercises/new/", views.plannedsessionexercise_create, name="plannedsessionexercise_create"),
    path("plans/<int:plan_pk>/sessions/<int:session_id>/exercises/<int:item_id>/edit/", views.plannedsessionexercise_update, name="plannedsessionexercise_update"),
    path("plans/<int:plan_pk>/sessions/<int:session_id>/exercises/<int:item_id>/delete/", views.plannedsessionexercise_delete, name="plannedsessionexercise_delete"),
]
