from django.contrib import admin
from django.contrib.sitemaps.views import sitemap
from django.urls import include, path

from core.seo_views import robots_txt
from core.sitemaps import (
    PublicArticleSitemap,
    PublicEventSitemap,
    PublicPostSitemap,
    PublicProfileSitemap,
)

sitemaps = {
    "profiles": PublicProfileSitemap,
    "posts": PublicPostSitemap,
    "events": PublicEventSitemap,
    "articles": PublicArticleSitemap,
}

urlpatterns = [
    path("admin/", admin.site.urls),
    path("sitemap.xml", sitemap, {"sitemaps": sitemaps}, name="sitemap"),
    path("robots.txt", robots_txt, name="robots_txt"),
    path("accounts/", include("accounts.urls")),
    path("", include("core.urls")),
    path("", include("bookings.urls")),
    path("profiles/", include("profiles.urls")),
    path("taxonomy/", include("taxonomy.urls")),
    path("media/", include("media.urls")),
    path("locations/", include("locations.urls")),
    path("organizations/", include("organizations.urls")),
    path("posts/", include("posts.urls")),
    path("connections/", include("connections.urls")),
    path("communities/", include("communities.urls")),
    path("messaging/", include("messaging.urls")),
    path("notifications/", include("notifications.urls")),
    path("teams/", include("teams.urls")),
    path("challenges/", include("challenges.urls")),
    path("recruitment/", include("recruitment.urls")),
    path("jobs/", include("jobs.urls")),
    path("events/", include("events.urls")),
    path("education/", include("education.urls")),
    path("videos/", include("videos.urls")),
    path("discovery/", include("discovery.urls")),
    path("reputation/", include("reputation.urls")),
    path("verification/", include("verification.urls")),
    path("privacy/", include("privacy.urls")),
    path("payments/", include("payments.urls")),
    path("coaching/", include("coaching.urls")),
    path("health/", include("health.urls")),
    path("wearables/", include("wearables.urls")),
    path("training/", include("training.urls")),
    path("athletes/", include("athletes.urls")),
    path("gamification/", include("gamification.urls")),
    path("music/", include("music.urls")),
    path("analytics/", include("analytics.urls")),
    path("api/", include("api.urls")),
    path("marketing/", include("marketing.urls")),
    path("moderation/", include("moderation.urls")),
    path("shop/", include("shop.urls")),
    path("releases/", include("releases.urls")),
]

handler400 = "core.views.bad_request"
handler403 = "core.views.permission_denied"
handler404 = "core.views.page_not_found"
handler500 = "core.views.server_error"
