from django.urls import path

from . import views

app_name = "music"

urlpatterns = [
    path("links/", views.musicaccountlink_list, name="musicaccountlink_list"),
    path("links/new/", views.music_account_link, name="music_account_link"),
    path("links/<int:pk>/unlink/", views.music_account_unlink, name="music_account_unlink"),
    path("playlists/", views.musicplaylist_list, name="musicplaylist_list"),
    path("discover/", views.musicplaylist_discover, name="musicplaylist_discover"),
    path("playlists/new/", views.music_playlist_create, name="music_playlist_create"),
    path("playlists/<int:pk>/edit/", views.musicplaylist_update, name="musicplaylist_update"),
    path("playlists/<int:pk>/delete/", views.musicplaylist_delete, name="musicplaylist_delete"),
    path("playlists/<int:pk>/", views.music_playlist_detail, name="musicplaylist_detail"),
    path("playlists/<int:pk>/follow/", views.music_playlist_follow, name="music_playlist_follow"),
    path("playlists/<int:pk>/copy/", views.music_playlist_copy, name="music_playlist_copy"),
    path("playlists/<int:pk>/feature/", views.music_playlist_toggle_featured, name="music_playlist_toggle_featured"),
    path("playlists/<int:pk>/tracks/add/", views.music_playlist_add_track, name="music_playlist_add_track"),
    path("playlists/<int:pk>/tracks/<int:track_id>/remove/", views.music_playlist_remove_track, name="music_playlist_remove_track"),
    path("playlists/<int:pk>/tracks/<int:track_id>/move/", views.music_playlist_move_track, name="music_playlist_move_track"),
    path("challenges/", views.musicchallenge_list, name="musicchallenge_list"),
    path("challenges/new/", views.music_challenge_create, name="music_challenge_create"),
    path("challenges/<slug:slug>/", views.musicchallenge_detail, name="musicchallenge_detail"),
    path("challenges/<slug:slug>/join/", views.music_challenge_join, name="music_challenge_join"),
]
