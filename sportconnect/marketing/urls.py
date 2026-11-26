from django.urls import path

from . import views

app_name = "marketing"

urlpatterns = [
    path("sponsors/", views.sponsor_list, name="sponsor_list"),
    path("sponsors/new/", views.SponsorCreateView.as_view(), name="sponsor_create"),
    path("sponsors/<int:pk>/edit/", views.SponsorUpdateView.as_view(), name="sponsor_update"),
    path("sponsors/<int:pk>/delete/", views.SponsorDeleteView.as_view(), name="sponsor_delete"),
    path("ad-placements/submit/", views.AdPlacementSubmitView.as_view(), name="adplacement_submit"),
    path("ad-placements/mine/", views.MyAdPlacementsView.as_view(), name="adplacement_mine"),
    path("ad-placements/mine/<int:pk>/edit/", views.MyAdPlacementUpdateView.as_view(), name="adplacement_mine_update"),
    path("ad-placements/mine/<int:pk>/withdraw/", views.adplacement_withdraw, name="adplacement_withdraw"),
    path("ad-placements/", views.AdPlacementListView.as_view(), name="adplacement_list"),
    path("ad-placements/new/", views.AdPlacementCreateView.as_view(), name="adplacement_create"),
    path("ad-placements/<int:pk>/edit/", views.AdPlacementUpdateView.as_view(), name="adplacement_update"),
    path("ad-placements/<int:pk>/delete/", views.AdPlacementDeleteView.as_view(), name="adplacement_delete"),
    path("sponsorships/new/", views.sponsorship_create, name="sponsorship_create"),
    path("sponsorships/<int:pk>/delete/", views.sponsorship_delete, name="sponsorship_delete"),
    path("referrals/", views.referral_list, name="referral_list"),
    path("referrals/generate/", views.referral_generate, name="referral_generate"),
    path("referrals/attribute/", views.referral_attribute, name="referral_attribute"),
    path("revenue-shares/", views.RevenueShareListView.as_view(), name="revenueshare_list"),
    path("revenue-shares/new/", views.RevenueShareCreateView.as_view(), name="revenueshare_create"),
    path("revenue-shares/<int:pk>/edit/", views.RevenueShareUpdateView.as_view(), name="revenueshare_update"),
    path("revenue-shares/<int:pk>/delete/", views.RevenueShareDeleteView.as_view(), name="revenueshare_delete"),
    path("revenue-shares/<int:pk>/mark-paid/", views.revenue_share_mark_paid, name="revenueshare_mark_paid"),
    path("earnings/", views.MyRevenueSharesView.as_view(), name="revenue_share_mine"),
    path("ads/<int:pk>/impression/", views.ad_impression, name="ad_impression"),
    path("ads/<int:pk>/click/", views.ad_click, name="ad_click"),
]
