from django.urls import path

from . import views

app_name = "releases"

urlpatterns = [
    path("", views.ReleaseNoteListView.as_view(), name="releasenote_list"),
    path("new/", views.ReleaseNoteCreateView.as_view(), name="releasenote_create"),
    path("<slug:slug>/", views.ReleaseNoteDetailView.as_view(), name="releasenote_detail"),
    path("<slug:slug>/edit/", views.ReleaseNoteUpdateView.as_view(), name="releasenote_update"),
    path("<slug:slug>/publish/", views.releasenote_publish, name="releasenote_publish"),
    path("<slug:slug>/unpublish/", views.releasenote_unpublish, name="releasenote_unpublish"),
    path("<slug:slug>/archive/", views.releasenote_archive, name="releasenote_archive"),
]
