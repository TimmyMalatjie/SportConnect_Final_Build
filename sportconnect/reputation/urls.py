from django.urls import path

from . import views

app_name = "reputation"

urlpatterns = [
    path("reviews/", views.review_list, name="review_list"),
    path("reviews/mine/", views.myreviews_list, name="myreviews_list"),
    path("reviews/written/", views.mywrittenreviews_list, name="mywrittenreviews_list"),
    path("reviews/new/", views.review_create, name="review_create"),
    path("reviews/<int:pk>/edit/", views.review_update, name="review_update"),
    path("reviews/<int:pk>/delete/", views.review_delete, name="review_delete"),
    path("reviews/<int:pk>/respond/", views.review_respond, name="review_respond"),
    path("reviews/<int:pk>/", views.review_detail, name="review_detail"),
    path("endorsements/new/", views.endorsement_create, name="endorsement_create"),
    path("endorsements/<int:pk>/delete/", views.EndorsementDeleteView.as_view(), name="endorsement_delete"),
    path("testimonials/", views.testimonial_list, name="testimonial_list"),
    path("testimonials/new/", views.testimonial_create, name="testimonial_create"),
    path("testimonials/<int:pk>/edit/", views.TestimonialUpdateView.as_view(), name="testimonial_update"),
    path("testimonials/<int:pk>/delete/", views.TestimonialDeleteView.as_view(), name="testimonial_delete"),
]
