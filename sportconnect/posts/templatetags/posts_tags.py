from django import template
from django.utils.safestring import mark_safe

from core.sanitize import sanitize_html
from posts.constants import (
    PROFESSIONAL_ROLE_LABELS,
    RICH_BODY_POST_TYPES,
    VISIBILITY_META,
)

register = template.Library()


@register.simple_tag
def get_reaction_choices():
    from posts.constants import REACTION_CHOICES

    return REACTION_CHOICES


@register.inclusion_tag("posts/partials/_reaction_bar.html", takes_context=True)
def render_reaction_bar(context, post, mode="full"):
    """Render the 5-way reaction bar (or summary emoji strip) for a post.

    ``mode``: "full" (default) renders the submit form; "summary" renders the
    compact strip of emojis the current user has reacted with.
    """
    feed_ctx = context.get("feed_ctx")
    pctx = feed_ctx.get(post.pk) if isinstance(feed_ctx, dict) else None
    my_reactions = (pctx or {}).get("my_reactions") or set()
    return {
        "post": post,
        "my_reactions": my_reactions,
        "mode": mode,
    }


@register.filter
def rich_body(post):
    """Sanitized HTML body for rich-text post types; '' for plain-text posts."""
    if post is None or post.post_type not in RICH_BODY_POST_TYPES:
        return ""
    return mark_safe(sanitize_html(post.body, rich=True))


@register.filter
def dict_get(mapping, key):
    if isinstance(mapping, dict):
        return mapping.get(key)
    return None


@register.filter
def author_role_label(user):
    """Return the author's role badge label: professional type, athlete, or signup role."""
    if user is None:
        return ""
    try:
        profile = user.profile
    except Exception:
        return ""
    professional = getattr(profile, "professional_profile", None)
    if professional is not None:
        return PROFESSIONAL_ROLE_LABELS.get(
            professional.professional_type, professional.get_professional_type_display()
        )
    if getattr(profile, "athlete_profile", None) is not None:
        return "Athlete"
    signup_role = getattr(user, "signup_role", "")
    return signup_role.replace("_", " ").title() if signup_role else ""


@register.filter
def visibility_meta(visibility):
    return VISIBILITY_META.get(visibility, ("", ""))


@register.filter
def visibility_icon(visibility):
    return visibility_meta(visibility)[0]


@register.filter
def visibility_label(visibility):
    return visibility_meta(visibility)[1]



