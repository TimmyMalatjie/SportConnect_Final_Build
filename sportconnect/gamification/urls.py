from django.urls import path

from . import views

app_name = "gamification"

urlpatterns = [
    path("badges/", views.badge_list, name="badge_list"),
    path("badges/new/", views.badge_create, name="badge_create"),
    path("badges/mine/", views.my_badges, name="badgeaward_list"),
    path("badges/<slug:slug>/edit/", views.badge_update, name="badge_update"),
    path("badges/<slug:slug>/delete/", views.badge_delete, name="badge_delete"),
    path("badges/<slug:slug>/", views.badge_detail, name="badge_detail"),
    path("leaderboards/", views.leaderboard_list, name="leaderboard_list"),
    path("leaderboards/new/", views.leaderboard_create, name="leaderboard_create"),
    path("leaderboards/<slug:slug>/edit/", views.leaderboard_update, name="leaderboard_update"),
    path("leaderboards/<slug:slug>/delete/", views.leaderboard_delete, name="leaderboard_delete"),
    path("leaderboards/<slug:slug>/", views.leaderboard_detail, name="leaderboard_detail"),
    path("points/", views.pointsentry_list, name="pointsentry_list"),
    path("streaks/", views.userstreak_list, name="userstreak_list"),
    path("progress/", views.progress, name="progress"),
    path("levels/", views.leveldefinition_list, name="leveldefinition_list"),
    path("levels/new/", views.leveldefinition_create, name="leveldefinition_create"),
    path("levels/<int:pk>/edit/", views.leveldefinition_update, name="leveldefinition_update"),
    path("levels/<int:pk>/delete/", views.leveldefinition_delete, name="leveldefinition_delete"),
]
