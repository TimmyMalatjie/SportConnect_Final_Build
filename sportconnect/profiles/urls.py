from django.urls import path

from . import views

app_name = "profiles"

urlpatterns = [
    path("", views.ProfileListView.as_view(), name="profile_list"),
    path("edit/", views.ProfileUpdateView.as_view(), name="profile_update"),
    path("athlete-stats/", views.AthleteProfileUpdateView.as_view(), name="athlete_profile_update"),
    path("professional-profile/", views.ProfessionalProfileUpdateView.as_view(), name="professional_profile_update"),
    path("achievements/new/", views.AchievementCreateView.as_view(), name="achievement_create"),
    path("achievements/<int:pk>/edit/", views.AchievementUpdateView.as_view(), name="achievement_update"),
    path("achievements/<int:pk>/delete/", views.AchievementDeleteView.as_view(), name="achievement_delete"),
    path("qualifications/new/", views.QualificationCreateView.as_view(), name="qualification_create"),
    path("qualifications/<int:pk>/edit/", views.QualificationUpdateView.as_view(), name="qualification_update"),
    path("qualifications/<int:pk>/delete/", views.QualificationDeleteView.as_view(), name="qualification_delete"),
    path("specializations/new/", views.SpecializationCreateView.as_view(), name="specialization_create"),
    path("specializations/<int:pk>/edit/", views.SpecializationUpdateView.as_view(), name="specialization_update"),
    path("specializations/<int:pk>/delete/", views.SpecializationDeleteView.as_view(), name="specialization_delete"),
    path("nearby/", views.NearbyProfilesView.as_view(), name="profile_nearby"),
    path("my-stuff/", views.MyStuffView.as_view(), name="my_stuff"),
    path("<slug:slug>/embed/", views.ProfileEmbedView.as_view(), name="profile_embed"),
    path("<slug:slug>/", views.ProfileDetailView.as_view(), name="profile_detail"),
]
