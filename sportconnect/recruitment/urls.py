from django.urls import path

from . import views

app_name = "recruitment"

urlpatterns = [
    path("scout/", views.talent_scout, name="talent_scout"),
    path("", views.recruitmentpost_list, name="recruitmentpost_list"),
    path("new/", views.recruitmentpost_create, name="recruitmentpost_create"),
    path("applications/", views.recruitmentapplication_list, name="recruitmentapplication_list"),
    path("<slug:slug>/edit/", views.recruitmentpost_update, name="recruitmentpost_update"),
    path("<slug:slug>/delete/", views.recruitmentpost_delete, name="recruitmentpost_delete"),
    path("<slug:slug>/", views.recruitmentpost_detail, name="recruitmentpost_detail"),
    path("<slug:slug>/apply/", views.recruitmentpost_apply, name="recruitmentpost_apply"),
    path("applications/<int:pk>/", views.recruitmentapplication_detail, name="recruitmentapplication_detail"),
    path("applications/<int:pk>/review/", views.recruitmentapplication_review, name="recruitmentapplication_review"),
    path("applications/<int:pk>/withdraw/", views.recruitmentapplication_withdraw, name="recruitmentapplication_withdraw"),
    path("applications/<int:pk>/evaluate/", views.evaluation_create, name="evaluation_create"),
    path("applications/<int:pk>/scorecard/", views.evaluation_scorecard, name="evaluation_scorecard"),
    path("<slug:slug>/trials/new/", views.trialsession_create, name="trialsession_create"),
    path("trials/<int:pk>/edit/", views.trialsession_update, name="trialsession_update"),
    path("trials/<int:pk>/delete/", views.trialsession_delete, name="trialsession_delete"),
    path("<slug:slug>/invitations/new/", views.trialinvitation_create, name="trialinvitation_create"),
    path("invitations/<int:pk>/respond/", views.trialinvitation_respond, name="trialinvitation_respond"),
    path("invitations/<int:pk>/update/", views.trialinvitation_update, name="trialinvitation_update"),
    path("<slug:slug>/evaluation-forms/new/", views.evaluationform_create, name="evaluationform_create"),
    path("evaluation-forms/<int:pk>/edit/", views.evaluationform_update, name="evaluationform_update"),
    path("evaluation-forms/<int:pk>/delete/", views.evaluationform_delete, name="evaluationform_delete"),
]
