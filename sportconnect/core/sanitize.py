"""HTML sanitization for user-generated content.

Posts, comments and encouragement messages are plain text — all markup is
stripped. Article bodies allow a small rich-text subset because the detail
template renders them with ``|safe``.
"""
import bleach

# Rich-text allowlist for education articles (rendered via {{ body|safe }}).
RICH_ALLOWED_TAGS = [
    "p", "br", "hr", "strong", "b", "em", "i", "u", "s",
    "ul", "ol", "li", "blockquote", "code", "pre",
    "h1", "h2", "h3", "h4", "a", "img",
]
RICH_ALLOWED_ATTRIBUTES = {
    "a": ["href", "title", "rel"],
    "img": ["src", "alt", "title", "width", "height"],
}
RICH_ALLOWED_PROTOCOLS = ["http", "https", "mailto"]


def sanitize_html(value, rich=False):
    """Return sanitized HTML. ``rich=True`` keeps the article allowlist;
    otherwise every tag is stripped (plain-text content)."""
    if not value:
        return value
    if rich:
        return bleach.clean(
            value,
            tags=RICH_ALLOWED_TAGS,
            attributes=RICH_ALLOWED_ATTRIBUTES,
            protocols=RICH_ALLOWED_PROTOCOLS,
            strip=True,
        )
    return bleach.clean(value, tags=[], attributes={}, strip=True)
