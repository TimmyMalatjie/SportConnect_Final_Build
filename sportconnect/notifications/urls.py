from django.urls import path

from . import views

app_name = "notifications"

urlpatterns = [
    path("", views.notification_list, name="notification_list"),
    path("<uuid:public_id>/", views.notification_detail, name="notification_detail"),
    path("<uuid:public_id>/read/", views.notification_mark_read, name="notification_mark_read"),
    path("read-all/", views.notification_mark_all_read, name="notification_mark_all_read"),
    path("preferences/", views.notificationpreference_update, name="notificationpreference_update"),
    path("preferences/reset/", views.notificationpreference_reset, name="notificationpreference_reset"),
    path("devices/<int:pk>/revoke/", views.devicetoken_revoke, name="devicetoken_revoke"),
]
