from django.urls import path

from . import views

app_name = "locations"

urlpatterns = [
    path("map/", views.map_explorer, name="map_explorer"),
    path("provinces/", views.province_list, name="province_list"),
    path("provinces/new/", views.province_create, name="province_create"),
    path("provinces/<int:pk>/", views.province_detail, name="province_detail"),
    path("provinces/<int:pk>/edit/", views.province_update, name="province_update"),
    path("provinces/<int:pk>/delete/", views.province_delete, name="province_delete"),
    path("cities/", views.city_list, name="city_list"),
    path("cities/new/", views.city_create, name="city_create"),
    path("cities/<int:pk>/", views.city_detail, name="city_detail"),
    path("cities/<int:pk>/edit/", views.city_update, name="city_update"),
    path("cities/<int:pk>/delete/", views.city_delete, name="city_delete"),
    path("suburbs/", views.suburb_list, name="suburb_list"),
    path("suburbs/new/", views.suburb_create, name="suburb_create"),
    path("suburbs/<int:pk>/", views.suburb_detail, name="suburb_detail"),
    path("suburbs/<int:pk>/edit/", views.suburb_update, name="suburb_update"),
    path("suburbs/<int:pk>/delete/", views.suburb_delete, name="suburb_delete"),
    path("suburbs/<int:pk>/safety-rating/", views.area_safety_rating, name="area_safety_rating"),
    path("venues/", views.venue_list, name="venue_list"),
    path("venues/new/", views.venue_create, name="venue_create"),
    path("venues/<int:pk>/", views.venue_detail, name="venue_detail"),
    path("venues/<int:pk>/edit/", views.venue_update, name="venue_update"),
    path("venues/<int:pk>/delete/", views.venue_delete, name="venue_delete"),
    path("routes/", views.route_list, name="route_list"),
    path("routes/new/", views.RouteCreateView.as_view(), name="route_create"),
    path("routes/<slug:slug>/edit/", views.RouteUpdateView.as_view(), name="route_update"),
    path("routes/<slug:slug>/delete/", views.route_delete, name="route_delete"),
    path("routes/<slug:slug>/safety-rating/", views.route_safety_rating, name="route_safety_rating"),
    path("routes/<slug:slug>/", views.route_detail, name="route_detail"),
    path("venues/<int:pk>/check-in/", views.venue_checkin, name="venue_checkin"),
]
