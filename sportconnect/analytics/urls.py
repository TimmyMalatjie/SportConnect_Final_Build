from django.urls import path

from . import views

app_name = "analytics"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("daily-metrics/", views.dailymetric_list, name="dailymetric_list"),
    path("creator-hub/", views.creator_hub, name="creator_hub"),
]
