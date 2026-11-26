from django.urls import path

from . import views

app_name = "organizations"

urlpatterns = [
    path("", views.organization_list, name="organization_list"),
    path("new/", views.organization_create, name="organization_create"),
    path("<slug:slug>/", views.organization_detail, name="organization_detail"),
    path("<slug:slug>/manage/", views.organization_manage, name="organization_manage"),
    path("<slug:slug>/edit/", views.organization_update, name="organization_update"),
    path("<slug:slug>/delete/", views.organization_delete, name="organization_delete"),
    path("<slug:slug>/join/", views.organization_join, name="organization_join"),
    path("<slug:slug>/leave/", views.organization_leave, name="organization_leave"),
    path("<slug:slug>/members/<int:pk>/role/", views.organization_member_role, name="organization_member_role"),
    path("<slug:slug>/members/<int:pk>/remove/", views.organization_member_remove, name="organization_member_remove"),
    path("<slug:slug>/members/<int:pk>/status/", views.organization_member_status, name="organization_member_status"),
]
