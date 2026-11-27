"""
Platform-wide constants.
All stored values match Section 6 of the naming conventions exactly.
"""

# Visibility
VISIBILITY_PUBLIC = "public"
VISIBILITY_CONNECTIONS = "connections"
VISIBILITY_CIRCLE = "circle"
VISIBILITY_PRIVATE = "private"
VISIBILITY_CHOICES = [
    (VISIBILITY_PUBLIC, "Public"),
    (VISIBILITY_CONNECTIONS, "Connections"),
    (VISIBILITY_CIRCLE, "Training circle"),
    (VISIBILITY_PRIVATE, "Private"),
]

# Content status
STATUS_DRAFT = "draft"
STATUS_SCHEDULED = "scheduled"
STATUS_PUBLISHED = "published"
STATUS_ARCHIVED = "archived"
STATUS_REMOVED = "removed"

# Membership status
MEMBERSHIP_PENDING = "pending"
MEMBERSHIP_ACTIVE = "active"
MEMBERSHIP_LEFT = "left"
MEMBERSHIP_REMOVED = "removed"
MEMBERSHIP_BANNED = "banned"

# Join policy
JOIN_PUBLIC = "public"
JOIN_REQUEST = "request"
JOIN_INVITE_ONLY = "invite_only"

# Reaction types
REACTION_LIKE = "like"
REACTION_LOVE = "love"
REACTION_STRONG = "strong"
REACTION_FIRE = "fire"
REACTION_RESPECT = "respect"
REACTION_CHOICES = [
    (REACTION_LIKE, "Like"),
    (REACTION_LOVE, "Love"),
    (REACTION_STRONG, "Strong"),
    (REACTION_FIRE, "Fire"),
    (REACTION_RESPECT, "Respect"),
]

# Roles (Django Group names)
ROLE_ATHLETE = "athlete"
ROLE_ENTHUSIAST = "enthusiast"
ROLE_COACH = "coach"
ROLE_PHYSIO = "physio"
ROLE_NUTRITIONIST = "nutritionist"
ROLE_TEAM_MANAGER = "team_manager"
ROLE_ORGANIZATION_ADMIN = "organization_admin"
ROLE_EVENT_ORGANIZER = "event_organizer"
ROLE_MODERATOR = "moderator"
ROLE_PLATFORM_ADMIN = "platform_admin"
ALL_ROLES = [
    ROLE_ATHLETE, ROLE_ENTHUSIAST, ROLE_COACH, ROLE_PHYSIO,
    ROLE_NUTRITIONIST, ROLE_TEAM_MANAGER, ROLE_ORGANIZATION_ADMIN,
    ROLE_EVENT_ORGANIZER, ROLE_MODERATOR, ROLE_PLATFORM_ADMIN,
]

# Units (Section 6)
UNIT_SECONDS = "seconds"
UNIT_MINUTES = "minutes"
UNIT_METERS = "meters"
UNIT_KILOMETERS = "kilometers"
UNIT_CENTIMETERS = "centimeters"
UNIT_KILOGRAMS = "kilograms"
UNIT_PERCENT = "percent"
UNIT_BPM = "bpm"
UNIT_WATTS = "watts"
UNIT_ML_PER_KG_MIN = "ml_per_kg_min"
UNIT_CHOICES = [
    (UNIT_SECONDS, "Seconds"),
    (UNIT_MINUTES, "Minutes"),
    (UNIT_METERS, "Meters"),
    (UNIT_KILOMETERS, "Kilometres"),
    (UNIT_CENTIMETERS, "Centimetres"),
    (UNIT_KILOGRAMS, "Kilograms"),
    (UNIT_PERCENT, "Percent"),
    (UNIT_BPM, "BPM"),
    (UNIT_WATTS, "Watts"),
    (UNIT_ML_PER_KG_MIN, "ml/kg/min"),
]

# Metric data source (Section 6)
SOURCE_MANUAL = "manual"
SOURCE_WEARABLE_SYNC = "wearable_sync"
SOURCE_COACH_ENTRY = "coach_entry"
SOURCE_IMPORT = "import"
SOURCE_CHOICES = [
    (SOURCE_MANUAL, "Manual"),
    (SOURCE_WEARABLE_SYNC, "Wearable sync"),
    (SOURCE_COACH_ENTRY, "Coach entry"),
    (SOURCE_IMPORT, "Import"),
]

# Currency
DEFAULT_CURRENCY = "ZAR"

# Profile limits
MAX_BIO_LENGTH = 500
MAX_QUALIFICATIONS = 20
MAX_ACHIEVEMENTS = 50

# Media limits
MAX_IMAGE_UPLOAD_MB = 10
MAX_VIDEO_UPLOAD_MB = 500
MAX_POST_MEDIA_ITEMS = 10

# Pagination
DEFAULT_PAGE_SIZE = 20

# Cache TTLs (seconds)
CACHE_TTL_FEED = 300
CACHE_TTL_PROFILE = 600
CACHE_TTL_LEADERBOARD = 3600

# Soft delete retention
SOFT_DELETE_RETENTION_DAYS = 30
