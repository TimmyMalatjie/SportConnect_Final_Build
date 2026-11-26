from django.urls import path

from . import views

app_name = "challenges"

urlpatterns = [
    path("", views.challenge_list, name="challenge_list"),
    path("new/", views.challenge_create, name="challenge_create"),
    path("<slug:slug>/", views.challenge_detail, name="challenge_detail"),
    path("<slug:slug>/edit/", views.challenge_update, name="challenge_update"),
    path("<slug:slug>/delete/", views.challenge_delete, name="challenge_delete"),
    path("<slug:slug>/join/", views.challenge_join, name="challenge_join"),
    path("<slug:slug>/withdraw/", views.challenge_withdraw, name="challenge_withdraw"),
    path("<slug:slug>/entry/", views.challenge_entry, name="challenge_entry"),
    path("<slug:slug>/share-result/", views.challenge_share_result, name="challenge_share_result"),
    path("<slug:slug>/chat/", views.challenge_chat, name="challenge_chat"),
    path("<slug:slug>/sync-wearables/", views.challenge_sync_wearables, name="challenge_sync_wearables"),
    # Lifecycle
    path("<slug:slug>/activate/", views.challenge_activate, name="challenge_activate"),
    path("<slug:slug>/complete/", views.challenge_complete, name="challenge_complete"),
    path("<slug:slug>/cancel/", views.challenge_cancel, name="challenge_cancel"),
    # Participants
    path(
        "<slug:slug>/participants/",
        views.challengeparticipation_list,
        name="challengeparticipation_list",
    ),
    path(
        "<slug:slug>/participants/<int:pk>/update/",
        views.challengeparticipation_update,
        name="challengeparticipation_update",
    ),
    # Entries
    path(
        "<slug:slug>/entries/<int:pk>/edit/",
        views.challengeentry_update,
        name="challengeentry_update",
    ),
    path(
        "<slug:slug>/entries/<int:pk>/delete/",
        views.challengeentry_delete,
        name="challengeentry_delete",
    ),
    # Teams
    path(
        "<slug:slug>/teams/new/",
        views.challengeteam_create,
        name="challengeteam_create",
    ),
    path(
        "<slug:slug>/teams/<int:pk>/delete/",
        views.challengeteam_delete,
        name="challengeteam_delete",
    ),
    # Fundraisers
    path(
        "<slug:slug>/fundraisers/new/",
        views.challengefundraiser_create,
        name="challengefundraiser_create",
    ),
    path(
        "<slug:slug>/fundraisers/<int:pk>/edit/",
        views.challengefundraiser_update,
        name="challengefundraiser_update",
    ),
    path(
        "<slug:slug>/fundraisers/<int:pk>/delete/",
        views.challengefundraiser_delete,
        name="challengefundraiser_delete",
    ),
    path(
        "<slug:slug>/fundraisers/<int:pk>/donate/",
        views.challengefundraiser_donate,
        name="challengefundraiser_donate",
    ),
]
