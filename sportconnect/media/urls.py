from django.urls import path

from . import views

app_name = "media"

urlpatterns = [
    path("storage/", views.storage_dashboard, name="storage_dashboard"),
    path("", views.MediaAssetListView.as_view(), name="mediaasset_list"),
    path("new/", views.MediaAssetCreateView.as_view(), name="mediaasset_create"),
    path("<int:pk>/", views.MediaAssetDetailView.as_view(), name="mediaasset_detail"),
    path("<int:pk>/edit/", views.MediaAssetUpdateView.as_view(), name="mediaasset_update"),
    path("<int:pk>/trim/", views.asset_trim, name="mediaasset_trim"),
    path("presign/", views.media_presign, name="media_presign"),
    path(
        "presign/<int:asset_id>/confirm/",
        views.media_presign_confirm,
        name="media_presign_confirm",
    ),
    path("<int:pk>/delete/", views.MediaAssetDeleteView.as_view(), name="mediaasset_delete"),
]
