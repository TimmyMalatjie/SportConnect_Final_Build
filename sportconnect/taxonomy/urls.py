from django.urls import path

from . import views

app_name = "taxonomy"

urlpatterns = [
    path("sports/", views.sport_list, name="sport_list"),
    path("sports/new/", views.sport_create, name="sport_create"),
    path("sports/<int:pk>/", views.sport_detail, name="sport_detail"),
    path("sports/<int:pk>/edit/", views.sport_update, name="sport_update"),
    path("sports/<int:pk>/delete/", views.sport_delete, name="sport_delete"),
    path("interests/", views.interest_list, name="interest_list"),
    path("my-interests/", views.my_interests, name="my_interests"),
    path("my-interests/<int:pk>/delete/", views.user_interest_delete, name="user_interest_delete"),
    path("interests/new/", views.interest_create, name="interest_create"),
    path("interests/<int:pk>/", views.interest_detail, name="interest_detail"),
    path("interests/<int:pk>/follow/", views.interest_follow, name="interest_follow"),
    path("interests/<int:pk>/unfollow/", views.interest_unfollow, name="interest_unfollow"),
    path("interests/<int:pk>/edit/", views.interest_update, name="interest_update"),
    path("interests/<int:pk>/delete/", views.interest_delete, name="interest_delete"),
    path("hashtags/", views.hashtag_list, name="hashtag_list"),
    path("hashtags/new/", views.hashtag_create, name="hashtag_create"),
    path("hashtags/<int:pk>/", views.hashtag_detail, name="hashtag_detail"),
    path("hashtags/<int:pk>/follow/", views.hashtag_follow, name="hashtag_follow"),
    path("hashtags/<int:pk>/unfollow/", views.hashtag_unfollow, name="hashtag_unfollow"),
    path("hashtags/<int:pk>/edit/", views.hashtag_update, name="hashtag_update"),
    path("hashtags/<int:pk>/delete/", views.hashtag_delete, name="hashtag_delete"),
]
