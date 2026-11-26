from django.urls import path

from . import views

app_name = "discovery"

urlpatterns = [
    path("search/", views.search, name="search"),
    path("explore/", views.explore, name="explore"),
    path("feed/", views.feed, name="feed"),
    path("feed/preferences/", views.feed_preferences, name="feed_preferences"),
    path("feed/generate/", views.generate_recommendations, name="generate_recommendations"),
    path("saved-searches/", views.savedsearch_list, name="savedsearch_list"),
    path("saved-searches/save/", views.savedsearch_save, name="savedsearch_save"),
    path("saved-searches/<int:pk>/", views.savedsearch_detail, name="savedsearch_detail"),
    path("saved-searches/<int:pk>/edit/", views.savedsearch_update, name="savedsearch_update"),
    path("saved-searches/<int:pk>/delete/", views.savedsearch_delete, name="savedsearch_delete"),
]
