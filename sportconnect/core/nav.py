"""Central navigation registry.

Single source of truth for the links rendered by the top navbar
(includes/_navbar.html) and the dashboard sidebar (layouts/dashboard.html). Each entry defines the URL name, default
label/icon, active-state matching rule, optional badge context key and
optional role restriction.

Role gating: a spec may carry "roles": [...] (User.signup_role values).
platform_admin and is_superuser bypass all role checks (see nav_tags.py).
Groups whose items are all filtered out are not rendered.

Surface-specific groupings live in NAVBAR_* and SIDEBAR_*
below; per-surface label overrides are allowed via (link_id, "Label")
tuples or {"link": id, "label": ...} dicts.
"""

# ── Role sets (values of accounts.User.SignupRole) ────────────────────
PERFORMANCE_ROLES = [
    "athlete", "coach", "physio", "nutritionist",
    "team_manager", "organization_admin", "platform_admin",
]
PROVIDER_ROLES = ["coach", "physio", "nutritionist", "platform_admin"]
ORG_ROLES = ["team_manager", "organization_admin", "event_organizer", "platform_admin"]
STAFF_ROLES = ["moderator", "platform_admin"]
ANALYTICS_ROLES = [
    "coach", "physio", "nutritionist",
    "team_manager", "organization_admin", "event_organizer", "platform_admin",
]
SCOUT_ROLES = ["coach", "team_manager", "organization_admin", "platform_admin"]

LINKS = {
    # ── Core ──
    "home": {"url": "core:home", "label": "Home", "icon": "🏠", "exact": "/"},
    "feed": {"url": "discovery:feed", "label": "Feed", "icon": "📰", "match": "feed"},
    "search": {"url": "discovery:search", "label": "Search", "icon": "🔍", "match": "/discovery/search"},
    "explore": {"url": "discovery:explore", "label": "Explore", "icon": "🧭", "match": "/discovery/explore"},
    "notifications": {"url": "notifications:notification_list", "label": "Notifications", "icon": "🔔", "match": "notifications", "match_not": "preferences", "badge": "unread_notification_count"},
    "notification_prefs": {"url": "notifications:notificationpreference_update", "label": "Notification Preferences", "icon": "🔔", "match": "notifications/preferences"},
    "messages": {"url": "messaging:conversation_list", "label": "Messages", "icon": "💬", "match": "messaging", "match_not": "/messaging/requests", "badge": "pending_message_request_count"},
    "message_requests": {"url": "messaging:messagerequest_list", "label": "Message Requests", "icon": "📨", "match": "/messaging/requests", "badge": "pending_message_request_count"},
    "analytics": {"url": "analytics:dashboard", "label": "Analytics", "icon": "📈", "match": "analytics", "roles": ANALYTICS_ROLES},
    "creator_hub": {"url": "analytics:creator_hub", "label": "Creator Hub", "icon": "🎬", "match": "/analytics/creator-hub", "roles": ANALYTICS_ROLES},
    "athlete_dashboard": {"url": "athletes:dashboard", "label": "Athlete Dashboard", "icon": "🏅", "match": "/athletes/dashboard/", "roles": PERFORMANCE_ROLES},
    "progress": {"url": "athletes:progress_charts", "label": "Progress", "icon": "📈", "sidebar_label": "Progress Charts", "match": "/athletes/progress", "roles": PERFORMANCE_ROLES},
    "calendar": {"url": "core:calendar", "label": "Calendar", "icon": "📆", "match": "/calendar/"},
    "directory": {"url": "core:directory", "label": "All pages", "icon": "🗂️", "match": "/all-pages/"},

    # ── Social ──
    "posts": {"url": "posts:post_list", "label": "Posts", "icon": "✍️", "match": "posts", "match_not": "posts/comments"},
    "post_create": {"url": "posts:post_create", "label": "New post", "icon": "✍️", "keywords": "create share write post update"},
    "comments": {"url": "posts:comment_list", "label": "Comments", "icon": "💬", "match": "posts/comments"},
    "athletes": {"url": "profiles:profile_list", "label": "Athletes", "icon": "👥", "match": "/profiles/", "match_not": "/profiles/nearby/"},
    "profile_nearby": {"url": "profiles:profile_nearby", "label": "Nearby Athletes", "icon": "📍", "navbar_label": "Nearby Athletes", "sidebar_label": "Nearby", "match": "nearby"},
    "my_profile": {"url": "profiles:profile_detail", "args": "user.profile.slug", "label": "My Profile", "icon": "👤", "match_url": "profile_detail"},
    "my_activity": {"url": "core:my_activity", "label": "My Activity", "icon": "📊", "match": "/activity"},
    "profile_update": {"url": "profiles:profile_update", "label": "Edit Profile", "icon": "✏️", "match_all": ["edit", "profiles"]},
    "athlete_profile_update": {"url": "profiles:athlete_profile_update", "label": "Athlete Stats", "icon": "🏃"},
    "professional_profile_update": {"url": "profiles:professional_profile_update", "label": "Professional Profile", "icon": "💼", "roles": PROVIDER_ROLES},
    "connections": {"url": "connections:connection_list", "label": "Connections", "icon": "🤝", "match_exact": "/connections/"},
    "connection_requests": {"url": "connections:connectionrequest_list", "label": "Connection Requests", "icon": "📨", "sidebar_label": "Requests", "match_all": ["requests", "connections"], "badge": "pending_connection_request_count"},
    "training_circles": {"url": "connections:trainingcircle_list", "label": "Training Circles", "icon": "⭕", "match": "circles"},
    "partner_requests": {"url": "connections:trainingpartnerrequest_list", "label": "Partner Requests", "icon": "🏃", "match": "partner-requests"},
    "mentorships": {"url": "connections:mentorshippairing_list", "label": "Mentorship", "icon": "🎓", "match": "mentorships"},
    "blocked": {"url": "connections:user_blocked_list", "label": "Blocked", "icon": "🚫", "match": "blocked"},
    "muted": {"url": "connections:user_muted_list", "label": "Muted Accounts", "icon": "🔇", "match": "connections/muted"},
    "purpose": {"url": "connections:purpose", "label": "Connect with Purpose", "icon": "🎯", "match": "/connections/purpose/"},
    "communities": {"url": "communities:community_list", "label": "Communities", "icon": "🌐", "match": "communities"},

    # ── Sport ──
    "events": {"url": "events:event_list", "label": "Events", "icon": "📅", "match": "events", "match_not": "series"},
    "event_create": {"url": "events:event_create", "label": "Create event", "icon": "📅", "keywords": "create organize event race meetup"},
    "event_series": {"url": "events:eventseries_list", "label": "Event Series", "icon": "📆", "match": "/events/series"},
    "challenges": {"url": "challenges:challenge_list", "label": "Challenges", "icon": "🎯", "match": "challenges"},
    "teams": {"url": "teams:team_list", "label": "Teams", "icon": "🏆", "match": "teams"},
    "organizations": {"url": "organizations:organization_list", "label": "Organizations", "icon": "🏢", "match": "organizations"},
    "recruitment": {"url": "recruitment:recruitmentpost_list", "label": "Recruitment", "icon": "📣", "match": "recruitment", "match_not": ["/recruitment/scout/", "/recruitment/applications/"]},
    "talent_scout": {"url": "recruitment:talent_scout", "label": "Talent Scouting", "icon": "🔎", "match": "/recruitment/scout/", "roles": SCOUT_ROLES},
    "recruitment_applications": {"url": "recruitment:recruitmentapplication_list", "label": "My Recruitment Applications", "icon": "📄", "match": "/recruitment/applications"},
    "venues": {"url": "locations:venue_list", "label": "Venues", "icon": "📍", "match": "venues"},
    "routes": {"url": "locations:route_list", "label": "Routes", "icon": "🗺", "match": "routes"},
    "cities": {"url": "locations:city_list", "label": "Cities", "icon": "🏙", "match": "cities"},
    "suburbs": {"url": "locations:suburb_list", "label": "Suburbs", "icon": "🏘", "match": "/locations/suburbs"},
    "provinces": {"url": "locations:province_list", "label": "Provinces", "icon": "🗺", "match": "provinces"},

    # ── Training & health ──
    "training_plans": {"url": "training:trainingplan_list", "label": "Training Plans", "icon": "📝", "match": "/training/plans", "roles": PERFORMANCE_ROLES},
    "training_plan_create": {"url": "training:trainingplan_create", "label": "New training plan", "icon": "📝", "keywords": "create plan workout schedule program", "roles": PERFORMANCE_ROLES},
    "workout_session_create": {"url": "training:workoutsession_create", "label": "Log Workout", "icon": "🏋️", "keywords": "log session workout exercise train", "roles": PERFORMANCE_ROLES},
    "workout_sessions": {"url": "training:workoutsession_list", "label": "Workout Sessions", "icon": "🏋️", "match": "workout-sessions", "roles": PERFORMANCE_ROLES},
    "exercise_library": {"url": "training:exercise_list", "label": "Exercise Library", "icon": "📖", "match": "exercises", "roles": PERFORMANCE_ROLES},
    "goals": {"url": "athletes:goal_list", "label": "Goals", "icon": "🎯", "sidebar_label": "Goals", "match": "goals", "roles": PERFORMANCE_ROLES},
    "personal_records": {"url": "athletes:personalrecord_list", "label": "My Records", "icon": "🏅", "match": "/athletes/records", "roles": PERFORMANCE_ROLES},
    "metrics": {"url": "athletes:performancemetric_list", "label": "My Stats", "icon": "📊", "match": "metrics", "roles": PERFORMANCE_ROLES},
    "measurements": {"url": "athletes:bodymeasurement_list", "label": "Measurements", "icon": "📏", "match": "measurements", "roles": PERFORMANCE_ROLES},
    "training_load": {"url": "athletes:trainingloadsnapshot_list", "label": "Training Load", "icon": "⚡", "match": "training-load", "roles": PERFORMANCE_ROLES},
    "competitions": {"url": "athletes:competitionentry_list", "label": "Competitions", "icon": "🏁", "match": "/athletes/competitions", "roles": PERFORMANCE_ROLES},
    "coaching": {"url": "coaching:coachingrelationship_list", "label": "Coaching", "icon": "🎓", "match": "coaching", "match_not": "/coaching/dashboard/", "roles": PERFORMANCE_ROLES},
    "professional_dashboard": {"url": "coaching:professional_dashboard", "label": "Professional Dashboard", "icon": "💼", "match": "/coaching/dashboard/", "roles": PROVIDER_ROLES},
    "wearables": {"url": "wearables:wearableconnection_list", "label": "Wearables", "icon": "⌚", "match": "wearables", "match_not": ["/wearables/dashboard/", "sync-runs"], "roles": PERFORMANCE_ROLES},
    "wearables_dashboard": {"url": "wearables:dashboard", "label": "Health Data", "icon": "⌚", "match": "/wearables/dashboard/", "roles": PERFORMANCE_ROLES},
    "synced_runs": {"url": "wearables:wearablesyncrun_list", "label": "Sync History", "icon": "🏃", "match": "sync-runs", "roles": PERFORMANCE_ROLES},
    "health": {"url": "health:medicalprofile_list", "label": "Health", "icon": "❤️", "match": "health", "roles": PERFORMANCE_ROLES},

    # ── Services & jobs ──
    "bookings": {"url": "bookings:booking_list", "label": "Bookings", "icon": "📋", "match": "bookings", "match_not": ["availability", "provider-bookings"]},
    "provider_bookings": {"url": "bookings:provider_bookings", "label": "Client Bookings", "icon": "📥", "match": "provider-bookings", "roles": PROVIDER_ROLES},
    "booking_create": {"url": "bookings:booking_create", "label": "Request a booking", "icon": "📋", "keywords": "book session appointment coach physio"},
    "service_create": {"url": "bookings:service_create", "label": "New Service", "icon": "🛎", "keywords": "create offer service listing provider", "roles": PROVIDER_ROLES},
    "my_services": {"url": "bookings:service_list", "label": "My Services", "icon": "🛎", "match": "services", "match_not": "packages", "roles": PROVIDER_ROLES},
    "service_packages": {"url": "bookings:servicepackage_list", "label": "Service Packages", "icon": "📦", "match": "packages", "roles": PROVIDER_ROLES},
    "availability": {"url": "bookings:availabilityrule_list", "label": "Availability", "icon": "🗓", "match": "availability", "roles": PROVIDER_ROLES},
    "jobs": {"url": "jobs:joblisting_list", "label": "Jobs", "icon": "💼", "sidebar_label": "Jobs", "match": "jobs", "match_not": ["/jobs/applications", "/jobs/alerts"]},
    "job_applications": {"url": "jobs:jobapplication_list", "label": "My Job Applications", "icon": "📄", "match": "/jobs/applications"},
    "job_alerts": {"url": "jobs:jobalert_list", "label": "Job Alerts", "icon": "🔔", "match": "/jobs/alerts"},
    "payments": {"url": "payments:payment_list", "label": "Payments", "icon": "💳", "match": "payments", "match_not": "invoices"},
    "invoices": {"url": "payments:invoice_list", "label": "Invoices", "icon": "🧾", "match": "invoices"},
    "shop_products": {"url": "shop:product_list", "label": "Shop", "icon": "🛍", "match": "shop", "match_not": ["cart", "wishlist", "orders"]},
    "cart": {"url": "shop:cart_view", "label": "Cart", "icon": "🛒", "match": "/shop/cart"},
    "wishlist": {"url": "shop:wishlist_view", "label": "Wishlist", "icon": "♥", "match": "/shop/wishlist"},
    "orders": {"url": "shop:order_list", "label": "Orders", "icon": "📦", "match": "/shop/orders"},

    # ── Content & learning ──
    "articles": {"url": "education:article_list", "label": "Articles", "icon": "📚", "match": "articles"},
    "article_create": {"url": "education:article_create", "label": "New article", "icon": "📚", "keywords": "write article guide blog post"},
    "learning_paths": {"url": "education:learningpath_list", "label": "Learning Paths", "icon": "🛤", "match": "learning-paths"},
    "learning_hub": {"url": "education:learning_hub", "label": "Learning Hub", "icon": "🎓", "match": "/education/learning/"},
    "news": {"url": "education:news_list", "label": "News", "icon": "📰", "match": "/education/news"},
    "quizzes": {"url": "education:quiz_list", "label": "Quizzes", "icon": "🧠", "match": "quizzes"},
    "collections": {"url": "education:collection_list", "label": "Collections", "icon": "📂", "match": "collections"},
    "bookmarks": {"url": "education:bookmark_list", "label": "Bookmarks", "icon": "🔖", "match": "bookmarks"},
    "videos": {"url": "videos:video_list", "label": "Videos", "icon": "🎬", "match": "/videos/", "match_not": ["playlists", "streams"]},
    "livestreams": {"url": "videos:livestream_list", "label": "Livestreams", "icon": "📡", "match": "/videos/streams"},
    "reels": {"url": "videos:reel_list", "label": "Reels", "icon": "🎞️", "match": "/videos/reels"},
    "video_playlists": {"url": "videos:playlist_list", "label": "Video Playlists", "icon": "📑", "match": "/videos/playlists"},
    "music": {"url": "music:musicplaylist_list", "label": "Music", "icon": "🎵", "match": "music", "match_not": ["music/links", "music/challenges"]},
    "music_accounts": {"url": "music:musicaccountlink_list", "label": "Music Accounts", "icon": "🔗", "match": "music/links"},
    "music_challenges": {"url": "music:musicchallenge_list", "label": "Music Challenges", "icon": "🎧", "match": "music/challenges"},
    "media": {"url": "media:mediaasset_list", "label": "Media", "icon": "🖼", "match": "media"},

    # ── Reputation & rewards ──
    "reviews": {"url": "reputation:review_list", "label": "Reviews", "icon": "⭐", "match": "/reputation/reviews", "match_not": ["/mine/", "/written/"]},
    "my_reviews": {"url": "reputation:myreviews_list", "label": "My Reviews", "icon": "⭐", "match": "/reviews/mine"},
    "written_reviews": {"url": "reputation:mywrittenreviews_list", "label": "Written Reviews", "icon": "✍️", "match": "/reviews/written"},
    "testimonials": {"url": "reputation:testimonial_list", "label": "Testimonials", "icon": "📝", "match": "testimonials"},
    "badges": {"url": "gamification:badge_list", "label": "Badges", "icon": "🏅", "match": "badges", "match_not": "mine"},
    "my_badges": {"url": "gamification:badgeaward_list", "label": "My Badges", "icon": "🎖", "navbar_label": "My Badges", "sidebar_label": "My Badges", "match_all": ["mine", "badges"]},
    "certificates": {"url": "events:my_certificates", "label": "Certificates", "icon": "📜", "match": "/events/certificates"},
    "leaderboards": {"url": "gamification:leaderboard_list", "label": "Leaderboards", "icon": "📊", "match": "leaderboards"},
    "points": {"url": "gamification:pointsentry_list", "label": "Points", "icon": "⭐", "match": "points"},
    "streaks": {"url": "gamification:userstreak_list", "label": "Streaks", "icon": "🔥", "match": "streaks"},
    "verification": {"url": "verification:verificationrequest_list", "label": "Verification", "icon": "✅", "match": "verification"},

    # ── Discover ──
    "sports": {"url": "taxonomy:sport_list", "label": "Sports", "icon": "🏅", "match": "sports"},
    "interests": {"url": "taxonomy:interest_list", "label": "Interests", "icon": "💡", "match": "interests"},
    "hashtags": {"url": "taxonomy:hashtag_list", "label": "Hashtags", "icon": "#", "match": "hashtags"},
    "saved_searches": {"url": "discovery:savedsearch_list", "label": "Saved Searches", "icon": "🔎", "match": "saved-searches"},
    "referrals": {"url": "marketing:referral_list", "label": "Referrals", "icon": "🔗", "match": "referrals"},
    "sponsors": {"url": "marketing:sponsor_list", "label": "Sponsors", "icon": "🤝", "match": "sponsors"},

    # ── Account & legal ──
    "privacy": {"url": "privacy:privacysetting_list", "label": "Privacy Settings", "icon": "🔒", "sidebar_label": "Privacy", "match": "privacy", "match_not": ["consents", "export", "deletion-requests"]},
    "legal_docs": {"url": "privacy:legaldocument_list", "label": "Legal Documents", "match": "legal"},
    "consents": {"url": "privacy:consentrecord_list", "label": "Privacy Consents", "icon": "📜", "sidebar_label": "Consents", "match": "consents"},
    "data_export": {"url": "privacy:dataexportrequest_list", "label": "Export My Data", "icon": "📤", "sidebar_label": "Export Data", "match": "export"},
    "data_deletion": {"url": "privacy:datadeletionrequest_list", "label": "My Deletion Requests", "icon": "🗑", "match": "deletion-requests"},
    "data_deletion_create": {"url": "privacy:datadeletionrequest_create", "label": "Request Data Deletion"},
    "account_settings": {"url": "accounts:account_settings", "label": "Settings", "icon": "⚙️", "match": "/accounts/settings"},
    "developer_portal": {"url": "api:developer_portal", "label": "Developer Portal", "icon": "🛠", "match": "/api/developer"},
    "endpoint_directory": {"url": "api:endpoint_directory", "label": "API Endpoints", "icon": "🗺️", "match": "/api/endpoints"},
    "whats_new": {"url": "releases:releasenote_list", "label": "What's New", "icon": "🆕", "match": "/releases", "badge": "unread_release_count"},
    "security": {"url": "accounts:account_security", "label": "Security", "icon": "🛡", "match": "security"},
    "api_keys": {"url": "api:apikey_list", "label": "API Keys", "icon": "🔑", "sidebar_label": "API Keys", "match": "api", "match_not": "api/webhooks"},
    "webhooks": {"url": "api:webhookendpoint_list", "label": "Webhooks", "icon": "🪝", "match": "api/webhooks"},
    "guidelines": {"url": "moderation:guidelines", "label": "Community Guidelines", "icon": "📋", "sidebar_label": "Guidelines", "match": "guidelines"},
    "safety_center": {"url": "moderation:safety_center", "label": "Safety Centre", "match": "safety"},
    "report_create": {"url": "moderation:report_create", "label": "Report Content", "icon": "🚩", "match": "reports/new"},
    "my_reports": {"url": "moderation:report_list", "label": "My Reports", "icon": "🚩", "match_all": ["moderation/reports"], "match_not": "new"},
    "appeals": {"url": "moderation:appeal_list", "label": "Appeals", "icon": "⚖️", "match": "moderation/appeals"},
    "moderation_cases": {"url": "moderation:moderationcase_list", "label": "Moderation Cases", "icon": "🛡", "match": "moderation/cases", "roles": STAFF_ROLES},
    "suspensions": {"url": "moderation:suspension_list", "label": "Suspensions", "icon": "⛔", "match": "moderation/suspensions", "roles": STAFF_ROLES},
}

# Link specs may be: "link_id", ("link_id", "Label override"),
# {"link": "link_id", "label": "...", "icon": "..."} or "divider".
# Groups may carry "roles" to hide the whole group and "auth_only" to
# hide their links from anonymous users.
#
# Every entry in LINKS is reachable: the sidebar/menu shows the grouped
# links below (collapsed until opened), the command palette and the
# "All pages" directory (core:directory) cover the rest.


def role_allows(user, roles):
    """True when ``roles`` is empty or ``user`` holds any listed role.

    Superusers bypass; users without ``has_role`` fall back to their
    primary ``signup_role``. Anonymous users only pass unrestricted specs.
    """
    if not roles:
        return True
    if getattr(user, "is_superuser", False):
        return True
    has_role = getattr(user, "has_role", None)
    if has_role is not None:
        return has_role(*roles)
    return getattr(user, "signup_role", None) in roles


# Quick actions surfaced in the command palette and the mobile "+" sheet.
# Role filtering comes from each link spec's "roles" key.
QUICK_ACTIONS = [
    "post_create",
    "workout_session_create",
    "training_plan_create",
    "booking_create",
    "service_create",
    "event_create",
    "article_create",
]

# The navbar is deliberately minimal: a couple of flat links, the
# notifications/messages icons and the user menu. All grouped
# navigation lives in the sidebar (and the "All pages" directory).
NAVBAR_TOP = ["events", "communities", "jobs", "directory"]
NAVBAR_AUTH_TOP = ["feed", "directory"]
NAVBAR_GUEST = ["posts", "articles"]

USER_MENU = [
    "my_profile", "account_settings", "privacy",
    "divider",
    "whats_new", "directory", "safety_center",
]

# The complete menu. Groups render collapsed unless they contain the
# active page; every link in LINKS appears here or as a group "action"
# so nothing is unreachable from plain browsing.
SIDEBAR_GROUPS = [
    {"label": "🏠 Home & Discover", "links": [
        "home", "feed", "my_activity", "explore", "search", "saved_searches",
        "notifications", "messages", "message_requests", "calendar",
        "whats_new", "sports", "interests", "hashtags", "directory",
    ]},
    {"label": "👥 Community", "links": [
        "posts", "comments", "athletes", "profile_nearby", "communities",
        "connections", "connection_requests", "training_circles",
        "partner_requests", "mentorships", "purpose", "blocked", "muted",
    ]},
    {"label": "🏋️ Training & Health", "roles": PERFORMANCE_ROLES, "links": [
        "athlete_dashboard", "progress", "analytics", "creator_hub",
        "training_plans", "workout_sessions", "workout_session_create",
        "exercise_library", "goals", "personal_records", "metrics",
        "measurements", "training_load", "competitions", "coaching",
        "professional_dashboard", "wearables", "wearables_dashboard",
        "synced_runs", "health",
    ]},
    {"label": "🏆 Events, Teams & Places", "links": [
        "events", "event_series", "challenges", "teams", "organizations",
        "recruitment", "talent_scout", "recruitment_applications",
        "venues", "routes", "cities", "suburbs", "provinces", "certificates",
    ]},
    {"label": "🛍️ Shop, Services & Jobs", "links": [
        "bookings", "provider_bookings", "my_services", "service_create",
        "service_packages", "availability", "jobs", "job_applications",
        "job_alerts", "payments", "invoices", "shop_products", "cart",
        "wishlist", "orders", "reviews", "my_reviews", "written_reviews",
        "testimonials", "verification",
    ]},
    {"label": "📚 Learn & Media", "links": [
        "articles", "learning_paths", "learning_hub", "news", "quizzes",
        "collections", "bookmarks", "videos", "livestreams", "reels",
        "video_playlists", "music", "music_accounts", "music_challenges",
        "media",
    ]},
    {"label": "⭐ Rewards", "links": [
        "badges", "my_badges", "leaderboards", "points", "streaks",
    ]},
    {"label": "👤 My Account", "auth_only": True, "links": [
        "my_profile", "profile_update", "athlete_profile_update",
        "professional_profile_update", "account_settings", "privacy",
        "consents", "data_export", "data_deletion", "data_deletion_create",
        "security", "api_keys", "webhooks", "notification_prefs",
        "guidelines", "safety_center", "report_create", "my_reports",
        "appeals", "legal_docs", "developer_portal", "endpoint_directory",
        "referrals", "sponsors",
    ]},
    {"label": "🛡️ Moderation", "roles": STAFF_ROLES, "links": [
        "moderation_cases", "suspensions",
    ]},
]


