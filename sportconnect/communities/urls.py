from django.urls import path

from . import views

app_name = "communities"

urlpatterns = [
    path("", views.community_list, name="community_list"),
    path("new/", views.community_create, name="community_create"),
    path("<slug:slug>/", views.community_detail, name="community_detail"),
    path("<slug:slug>/manage/", views.community_manage, name="community_manage"),
    path("<slug:slug>/edit/", views.community_update, name="community_update"),
    path("<slug:slug>/delete/", views.community_delete, name="community_delete"),
    path("<slug:slug>/join/", views.community_join, name="community_join"),
    path("<slug:slug>/leave/", views.community_leave, name="community_leave"),
    path("<slug:slug>/chat/", views.community_chat, name="community_chat"),
    path("<slug:slug>/follow/", views.community_follow, name="community_follow"),
    path("<slug:slug>/unfollow/", views.community_unfollow, name="community_unfollow"),
    # Member directory
    path(
        "<slug:slug>/members/",
        views.communitymembership_list,
        name="communitymembership_list",
    ),
    path(
        "<slug:slug>/members/<int:pk>/update/",
        views.communitymembership_update,
        name="communitymembership_update",
    ),
    path(
        "<slug:slug>/members/<int:pk>/role/",
        views.communitymembership_role,
        name="communitymembership_role",
    ),
    # Announcements
    path(
        "<slug:slug>/announcements/new/",
        views.communityannouncement_create,
        name="communityannouncement_create",
    ),
    path(
        "<slug:slug>/announcements/<int:pk>/edit/",
        views.communityannouncement_update,
        name="communityannouncement_update",
    ),
    path(
        "<slug:slug>/announcements/<int:pk>/delete/",
        views.communityannouncement_delete,
        name="communityannouncement_delete",
    ),
    path(
        "<slug:slug>/announcements/<int:pk>/pin/",
        views.communityannouncement_pin,
        name="communityannouncement_pin",
    ),
    # Resources
    path(
        "<slug:slug>/resources/new/",
        views.communityresource_create,
        name="communityresource_create",
    ),
    path(
        "<slug:slug>/resources/<int:pk>/edit/",
        views.communityresource_update,
        name="communityresource_update",
    ),
    path(
        "<slug:slug>/resources/<int:pk>/delete/",
        views.communityresource_delete,
        name="communityresource_delete",
    ),
    # Discussion threads
    path(
        "<slug:slug>/threads/new/",
        views.discussionthread_create,
        name="discussionthread_create",
    ),
    path(
        "<slug:slug>/threads/<int:pk>/",
        views.discussionthread_detail,
        name="discussionthread_detail",
    ),
    path(
        "<slug:slug>/threads/<int:pk>/edit/",
        views.discussionthread_update,
        name="discussionthread_update",
    ),
    path(
        "<slug:slug>/threads/<int:pk>/delete/",
        views.discussionthread_delete,
        name="discussionthread_delete",
    ),
    path(
        "<slug:slug>/threads/<int:pk>/pin/",
        views.discussionthread_pin,
        name="discussionthread_pin",
    ),
    path(
        "<slug:slug>/threads/<int:pk>/lock/",
        views.discussionthread_lock,
        name="discussionthread_lock",
    ),
    # Replies
    path(
        "<slug:slug>/replies/<int:pk>/edit/",
        views.discussionreply_update,
        name="discussionreply_update",
    ),
    path(
        "<slug:slug>/replies/<int:pk>/delete/",
        views.discussionreply_delete,
        name="discussionreply_delete",
    ),
    # Shared training plans
    path(
        "<slug:slug>/training-plans/new/",
        views.communitytrainingplan_create,
        name="communitytrainingplan_create",
    ),
    path(
        "<slug:slug>/training-plans/<int:pk>/delete/",
        views.communitytrainingplan_delete,
        name="communitytrainingplan_delete",
    ),
]
