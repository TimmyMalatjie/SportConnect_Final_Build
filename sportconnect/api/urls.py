from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from . import views, v2

app_name = "api"

urlpatterns = [
    # --- HTML management views ---
    path("developer/", views.DeveloperPortalView.as_view(), name="developer_portal"),
    path("endpoints/", views.EndpointDirectoryView.as_view(), name="endpoint_directory"),
    path("usage/", views.ApiUsageLogListView.as_view(), name="apiusagelog_list"),
    path("keys/", views.apikey_list, name="apikey_list"),
    path("keys/new/", views.apikey_create, name="apikey_create"),
    path("keys/reveal/", views.apikey_reveal, name="apikey_reveal"),
    path("keys/<uuid:public_id>/revoke/", views.apikey_revoke, name="apikey_revoke"),
    path("webhooks/", views.webhookendpoint_list, name="webhookendpoint_list"),
    path("webhooks/new/", views.webhookendpoint_create, name="webhookendpoint_create"),
    path("webhooks/<int:pk>/edit/", views.webhookendpoint_update, name="webhookendpoint_update"),
    path("webhooks/<int:pk>/delete/", views.webhookendpoint_delete, name="webhookendpoint_delete"),
    path("webhooks/process/", views.webhook_deliveries_process, name="webhook_deliveries_process"),

    # --- v1 public (no auth) ---
    path("v1/health/", views.public_health, name="public_health"),
    path("v1/events/", views.public_events, name="public_events"),
    path("v1/jobs/", views.public_jobs, name="public_jobs"),
    path("v1/articles/", views.public_articles, name="public_articles"),

    # --- v1 authenticated ---
    path("v1/me/", views.api_me, name="api_me"),
    path("v1/posts/", views.api_posts_create, name="api_posts"),
    path("v1/feed/", views.api_feed, name="api_feed"),
    path("v1/communities/", views.api_communities, name="api_communities"),
    path("v1/notifications/", views.api_notifications, name="api_notifications"),
    path("v1/notifications/mark-read/", views.api_notifications_mark_read, name="api_notifications_mark_read"),
    path("v1/profiles/<slug:slug>/", views.api_profile, name="api_profile"),
    path("v1/services/", views.api_services, name="api_services"),
    path("v1/bookings/", views.api_bookings, name="api_bookings"),
    path("v1/teams/", views.api_teams, name="api_teams"),
    path("v1/events/", views.api_events, name="api_events"),
    path("v1/events/<slug:slug>/rsvp/", views.api_event_rsvp, name="api_event_rsvp"),
    path("v1/conversations/", views.api_conversations, name="api_conversations"),
    path(
        "v1/conversations/<uuid:public_id>/messages/",
        views.api_conversation_messages,
        name="api_conversation_messages",
    ),
    path("v1/workouts/", views.api_workouts, name="api_workouts"),
    path("v1/challenges/", views.api_challenges, name="api_challenges"),
    path("v1/payments/", views.api_payments, name="api_payments"),
    path("v1/health/shares/", views.api_health_shares, name="api_health_shares"),

    # --- v2 (JWT) ---
    path("v2/auth/token/", v2.TokenObtainView.as_view(), name="v2_token_obtain"),
    path("v2/auth/token/refresh/", TokenRefreshView.as_view(), name="v2_token_refresh"),
    path("v2/me/", v2.V2MeView.as_view(), name="v2_me"),
    path("v2/posts/", v2.V2PostListCreateView.as_view(), name="v2_posts"),
    path("v2/feed/", v2.V2FeedView.as_view(), name="v2_feed"),
    path("v2/notifications/", v2.V2NotificationListView.as_view(), name="v2_notifications"),
    path(
        "v2/notifications/read-all/",
        v2.V2NotificationMarkAllReadView.as_view(),
        name="v2_notifications_read_all",
    ),
]
