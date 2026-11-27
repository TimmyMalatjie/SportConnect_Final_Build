from django.urls import path

from . import views

app_name = "wearables"

urlpatterns = [
    path("dashboard/", views.wearable_dashboard, name="dashboard"),
    path("connections/", views.wearableconnection_list, name="wearableconnection_list"),
    path("connections/connect/", views.wearable_connect, name="wearable_connect"),
    path("oauth/callback/", views.wearable_oauth_callback, name="wearable_oauth_callback"),
    path("webhook/", views.wearable_webhook, name="wearable_webhook"),
    path("admin/strava-subscriptions/", views.strava_subscriptions, name="strava_subscriptions"),
    path("connections/<int:pk>/", views.wearableconnection_detail, name="wearableconnection_detail"),
    path("connections/<int:pk>/disconnect/", views.wearable_disconnect, name="wearable_disconnect"),
    path("connections/<int:pk>/sync/", views.wearable_sync, name="wearable_sync"),
    path("connections/<int:pk>/auto-post/", views.wearableconnection_auto_post, name="wearableconnection_auto_post"),
    path("connections/sync-all/", views.wearable_sync_all, name="wearable_sync_all"),
    path("activities/<int:pk>/", views.ImportedActivityDetailView.as_view(), name="importedactivity_detail"),
    path("activities/<int:pk>/share/", views.importedactivity_share, name="importedactivity_share"),
    path("sync-runs/", views.wearablesyncrun_list, name="wearablesyncrun_list"),
    # Manual entries
    path("sleep/new/", views.sleeprecord_create, name="sleeprecord_create"),
    path("sleep/<int:pk>/edit/", views.sleeprecord_update, name="sleeprecord_update"),
    path("sleep/<int:pk>/delete/", views.sleeprecord_delete, name="sleeprecord_delete"),
    path("recovery/new/", views.recoverymetric_create, name="recoverymetric_create"),
    path("recovery/<int:pk>/edit/", views.recoverymetric_update, name="recoverymetric_update"),
    path("recovery/<int:pk>/delete/", views.recoverymetric_delete, name="recoverymetric_delete"),
    path("nutrition/new/", views.nutritionlogentry_create, name="nutritionlogentry_create"),
    path("nutrition/<int:pk>/edit/", views.nutritionlogentry_update, name="nutritionlogentry_update"),
    path("nutrition/<int:pk>/delete/", views.nutritionlogentry_delete, name="nutritionlogentry_delete"),
    path("daily-activity/new/", views.dailyactivitysummary_create, name="dailyactivitysummary_create"),
    path("daily-activity/<int:pk>/edit/", views.dailyactivitysummary_update, name="dailyactivitysummary_update"),
    path("daily-activity/<int:pk>/delete/", views.dailyactivitysummary_delete, name="dailyactivitysummary_delete"),
]
