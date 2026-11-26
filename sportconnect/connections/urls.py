from django.urls import path

from . import views

app_name = "connections"

urlpatterns = [
    path("", views.connection_list, name="connection_list"),
    path("purpose/", views.purpose, name="purpose"),
    path("circles/", views.trainingcircle_list, name="trainingcircle_list"),
    path("circles/new/", views.trainingcircle_create, name="trainingcircle_create"),
    path("circles/<slug:slug>/", views.trainingcircle_detail, name="trainingcircle_detail"),
    path("circles/<slug:slug>/edit/", views.trainingcircle_update, name="trainingcircle_update"),
    path("circles/<slug:slug>/delete/", views.trainingcircle_delete, name="trainingcircle_delete"),
    path("circles/<slug:slug>/data/", views.trainingcircle_data, name="trainingcircle_data"),
    path("circles/<slug:slug>/join/", views.trainingcircle_join, name="trainingcircle_join"),
    path("circles/<slug:slug>/leave/", views.trainingcircle_leave, name="trainingcircle_leave"),
    path("circles/<slug:slug>/members/<int:user_id>/remove/", views.trainingcircle_member_remove, name="trainingcircle_member_remove"),
    path("circles/<slug:slug>/members/<int:user_id>/approve/", views.trainingcircle_member_approve, name="trainingcircle_member_approve"),
    path("requests/", views.ConnectionRequestListView.as_view(), name="connectionrequest_list"),
    path("requests/users/<int:user_id>/", views.connectionrequest_create, name="connectionrequest_create"),
    path("requests/<int:pk>/<str:action>/", views.connectionrequest_respond, name="connectionrequest_respond"),
    path("users/<int:user_id>/follow/", views.user_follow, name="user_follow"),
    path("users/<int:user_id>/unfollow/", views.user_unfollow, name="user_unfollow"),
    path("users/<int:user_id>/block/", views.user_block, name="user_block"),
    path("users/<int:user_id>/unblock/", views.user_unblock, name="user_unblock"),
    path("users/<int:user_id>/mute/", views.user_mute, name="user_mute"),
    path("users/<int:user_id>/unmute/", views.user_unmute, name="user_unmute"),
    path("blocked/", views.user_blocked_list, name="user_blocked_list"),
    path("muted/", views.user_muted_list, name="user_muted_list"),
    path("muted-keywords/", views.mutedkeyword_list, name="mutedkeyword_list"),
    path("muted-keywords/new/", views.mutedkeyword_create, name="mutedkeyword_create"),
    path("muted-keywords/<int:pk>/delete/", views.mutedkeyword_delete, name="mutedkeyword_delete"),
    path("partner-requests/", views.TrainingPartnerRequestListView.as_view(), name="trainingpartnerrequest_list"),
    path("partner-requests/users/<int:user_id>/", views.trainingpartnerrequest_create, name="trainingpartnerrequest_create"),
    path("partner-requests/<int:pk>/<str:action>/", views.trainingpartnerrequest_respond, name="trainingpartnerrequest_respond"),
    path("mentorships/", views.MentorshipPairingListView.as_view(), name="mentorshippairing_list"),
    path("mentorships/users/<int:user_id>/", views.mentorshippairing_create, name="mentorshippairing_create"),
    path("mentorships/<int:pk>/end/", views.mentorshippairing_end, name="mentorshippairing_end"),
    path("collaborations/users/<int:user_id>/", views.collaborationrequest_create, name="collaborationrequest_create"),
    path("collaborations/<int:pk>/<str:action>/", views.collaborationrequest_respond, name="collaborationrequest_respond"),
]
