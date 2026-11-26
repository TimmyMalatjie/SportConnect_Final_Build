from django.urls import path

from . import views

app_name = "posts"

urlpatterns = [
    path("", views.post_list, name="post_list"),
    path("manage/", views.post_manager, name="content_studio"),
    path("calendar/", views.post_calendar, name="post_calendar"),
    path("new/", views.post_create, name="post_create"),
    path("autosave/", views.post_autosave, name="post_autosave"),
    path("<int:pk>/", views.post_detail, name="post_detail"),
    path("<int:pk>/edit/", views.post_update, name="post_update"),
    path("<int:pk>/delete/", views.post_delete, name="post_delete"),
    path("<int:pk>/react/", views.post_react, name="post_react"),
    path("<int:pk>/comment/", views.post_comment, name="post_comment"),
    path("media/<int:pk>/delete/", views.post_media_delete, name="post_media_delete"),
    path("media/<int:pk>/pair/", views.post_media_pair, name="post_media_pair"),
    path("<int:pk>/repost/", views.post_repost, name="post_repost"),
    path("<int:pk>/archive-toggle/", views.post_archive_toggle, name="post_archive_toggle"),
    path("<int:pk>/feature-toggle/", views.post_feature_toggle, name="post_feature_toggle"),
    path("encouragement/new/", views.encouragement_create, name="encouragement_create"),
    path("encouragement/", views.encouragement_inbox, name="encouragement_inbox"),
    path("comments/", views.comment_list, name="comment_list"),
    path("comments/<int:pk>/", views.comment_detail, name="comment_detail"),
    path("comments/<int:pk>/edit/", views.comment_update, name="comment_update"),
    path("comments/<int:pk>/delete/", views.comment_delete, name="comment_delete"),
]
