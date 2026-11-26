from .models import Reaction

REACTION_CHOICES = [
    ("👍", "Like", Reaction.ReactionType.LIKE),
    ("❤️", "Love", Reaction.ReactionType.LOVE),
    ("💪", "Strong", Reaction.ReactionType.STRONG),
    ("🔥", "Fire", Reaction.ReactionType.FIRE),
    ("🙌", "Respect", Reaction.ReactionType.RESPECT),
]

REACTION_LABELS = {
    value: label for _emoji, label, value in REACTION_CHOICES
}

VISIBILITY_META = {
    "public": ("🌐", "Public"),
    "connections": ("👥", "Connections"),
    "circle": ("◐", "Circle"),
    "private": ("🔒", "Private"),
}

PROFESSIONAL_ROLE_LABELS = {
    "coach": "Coach",
    "physio": "Physio",
    "nutritionist": "Nutritionist",
    "personal_trainer": "Personal Trainer",
    "therapist": "Therapist",
    "other": "Professional",
}

# Post types whose body may contain sanitized rich HTML (see core.sanitize).
RICH_BODY_POST_TYPES = {
    "training_update",
    "nutrition",
    "recovery_tip",
}
