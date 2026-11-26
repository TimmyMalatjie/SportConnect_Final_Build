from django.urls import path

from . import views

app_name = "teams"

urlpatterns = [
    path("", views.team_list, name="team_list"),
    path("new/", views.team_create, name="team_create"),
    path("<slug:slug>/edit/", views.team_update, name="team_update"),
    path("<slug:slug>/delete/", views.team_delete, name="team_delete"),
    path("<slug:slug>/", views.team_detail, name="team_detail"),
    path("<slug:slug>/join/", views.team_join, name="team_join"),
    path("<slug:slug>/leave/", views.team_leave, name="team_leave"),
    path("<slug:slug>/follow/", views.team_follow, name="team_follow"),
    path("<slug:slug>/unfollow/", views.team_unfollow, name="team_unfollow"),
    path("<slug:slug>/manage/", views.team_manage, name="team_manage"),
    path("<slug:slug>/roster/", views.team_roster, name="team_roster"),
    path("<slug:slug>/roster/<int:pk>/update/", views.team_membership_update, name="team_membership_update"),
    path("<slug:slug>/seasons/", views.season_list, name="season_list"),
    path("<slug:slug>/seasons/new/", views.season_create, name="season_create"),
    path("<slug:slug>/seasons/<int:pk>/edit/", views.season_update, name="season_update"),
    path("<slug:slug>/seasons/<int:pk>/delete/", views.season_delete, name="season_delete"),
    path("<slug:slug>/fixtures/", views.fixture_list, name="fixture_list"),
    path("<slug:slug>/fixtures/new/", views.fixture_create, name="fixture_create"),
    path("<slug:slug>/fixtures/<int:pk>/edit/", views.fixture_update, name="fixture_update"),
    path("<slug:slug>/fixtures/<int:pk>/delete/", views.fixture_delete, name="fixture_delete"),
    path("<slug:slug>/sessions/", views.session_list, name="session_list"),
    path("<slug:slug>/sessions/new/", views.session_create, name="session_create"),
    path("<slug:slug>/sessions/<int:session_id>/edit/", views.session_update, name="session_update"),
    path("<slug:slug>/sessions/<int:session_id>/delete/", views.session_delete, name="session_delete"),
    path("<slug:slug>/sessions/<int:session_id>/attendance/", views.attendance_view, name="attendance_view"),
    path("<slug:slug>/announcements/new/", views.team_announcement_create, name="team_announcement_create"),
    path("<slug:slug>/announcements/<int:pk>/edit/", views.TeamAnnouncementUpdateView.as_view(), name="team_announcement_update"),
    path("<slug:slug>/announcements/<int:pk>/delete/", views.TeamAnnouncementDeleteView.as_view(), name="team_announcement_delete"),
    path("<slug:slug>/documents/new/", views.team_document_create, name="team_document_create"),
    path("<slug:slug>/documents/<int:pk>/edit/", views.TeamDocumentUpdateView.as_view(), name="team_document_update"),
    path("<slug:slug>/documents/<int:pk>/delete/", views.TeamDocumentDeleteView.as_view(), name="team_document_delete"),
]
