from django.urls import path

from . import views
from .views import home

app_name = "core"

urlpatterns = [
    path("", home, name="home"),
    path("activity/", views.my_activity, name="my_activity"),
    path("all-pages/", views.directory, name="directory"),
    path("live/counts/", views.live_counts, name="live_counts"),
    path("live/stats/", views.live_stats, name="live_stats"),
    path("ads.txt", views.ads_txt, name="ads_txt"),
    path("calendar/", views.calendar, name="calendar"),
    path("calendar/feed/", views.calendar_feed, name="calendar_feed"),
    path("calendar/ics/", views.calendar_ics, name="calendar_ics"),
    path("maintenance/", views.maintenance, name="maintenance"),
    path("access-denied/", views.access_denied, name="access_denied"),
    path("palette-search/", views.palette_search, name="palette_search"),
]
