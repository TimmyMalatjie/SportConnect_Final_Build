import re
from collections import Counter


_STOP_WORDS = {
    "about", "after", "again", "also", "and", "are", "been", "before", "being",
    "could", "from", "have", "into", "just", "more", "most", "over", "some",
    "than", "that", "their", "there", "these", "they", "this", "through",
    "under", "very", "what", "when", "where", "which", "with", "would", "your",
}
_IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".svg")


def _value(form, post, name, default=""):
    if form is not None:
        cleaned_data = getattr(form, "cleaned_data", {})
        if name in cleaned_data:
            return cleaned_data[name]
        if form.is_bound:
            return form.data.get(name, default)
    return getattr(post, name, default)


def _is_image(upload):
    return (
        (getattr(upload, "content_type", "") or "").lower().startswith("image/")
        or upload.name.lower().endswith(_IMAGE_EXTENSIONS)
    )


def analyze_post_seo(post, form=None):
    body = str(_value(form, post, "body") or "")
    title = str(_value(form, post, "meta_title") or "").strip()
    description = str(_value(form, post, "meta_description") or "").strip()
    topic = str(_value(form, post, "topic") or "").strip()
    post_type = _value(form, post, "post_type")
    tags_value = _value(form, post, "hashtags_text", None)
    if tags_value is None:
        tags = list(post.hashtags.values_list("name", flat=True)) if post.pk else []
    elif isinstance(tags_value, (list, tuple)):
        tags = list(tags_value)
    else:
        tags = [value.lstrip("#").strip() for value in str(tags_value).split()]
    tags = [tag for tag in tags if tag]

    interests = None
    if form is not None and form.is_bound:
        cleaned_data = getattr(form, "cleaned_data", {})
        interests = cleaned_data.get("interests")
        if interests is None:
            from taxonomy.models import Interest

            interests = Interest.objects.filter(
                pk__in=form.data.getlist("interests")
            )
    elif post.pk:
        interests = post.interests.all()

    if isinstance(interests, (list, tuple)):
        interest_names = [
            getattr(interest, "name", str(interest)) for interest in interests
        ]
    else:
        interest_names = list(interests.values_list("name", flat=True)) if interests is not None else []

    sport = _value(form, post, "sport", None)
    if not hasattr(sport, "name") and form is not None and form.is_bound:
        from taxonomy.models import Sport

        sport = Sport.objects.filter(pk=form.data.get("sport")).first()
    keyword_suggestions = []
    for keyword in [*tags, *interest_names, topic, getattr(sport, "name", "")]:
        cleaned = str(keyword).strip()
        if cleaned and cleaned.casefold() not in {
            value.casefold() for value in keyword_suggestions
        }:
            keyword_suggestions.append(cleaned)

    words = re.findall(r"[A-Za-z0-9][A-Za-z0-9'-]{2,}", body.lower())
    common_terms = [
        word for word, _ in Counter(words).most_common()
        if word not in _STOP_WORDS and word not in {tag.lower() for tag in tags}
    ]
    for keyword in common_terms:
        if len(keyword_suggestions) >= 5:
            break
        if keyword not in {value.casefold() for value in keyword_suggestions}:
            keyword_suggestions.append(keyword)

    existing_images = []
    if post.pk:
        existing_images = [
            item.media
            for item in post.media_items.select_related("media")
            if item.media.is_image
        ]
    uploads = form.files.getlist("media_files") if form is not None else []
    pending_images = [upload for upload in uploads if _is_image(upload)]
    alt_texts = _value(form, post, "media_alt_texts", [])
    if isinstance(alt_texts, str):
        alt_texts = [line.strip() for line in alt_texts.splitlines() if line.strip()]
    alt_texts = list(alt_texts or [])
    alt_text_complete = all(
        bool((asset.alt_text or "").strip())
        and (asset.alt_text or "").strip() != asset.original_filename
        for asset in existing_images
    ) and len(alt_texts) >= len(pending_images) and all(
        str(alt_texts[index]).strip()
        for index in range(min(len(alt_texts), len(pending_images)))
    )

    body_word_count = len(re.findall(r"\b[\w'-]+\b", body))
    checks = [
        {
            "label": "Custom title (30–60 characters)",
            "passed": 30 <= len(title) <= 60,
            "tip": "Add a clear search title between 30 and 60 characters.",
        },
        {
            "label": "Search description (120–160 characters)",
            "passed": 120 <= len(description) <= 160,
            "tip": "Write a concise 120–160 character search description.",
        },
        {
            "label": "Useful post text (50+ words)",
            "passed": body_word_count >= 50,
            "tip": "Add helpful detail so readers and search engines understand the post.",
        },
        {
            "label": "Content category",
            "passed": bool(post_type),
            "tip": "Choose a post category.",
        },
        {
            "label": "Relevant topics or hashtags",
            "passed": bool(tags or interest_names or topic or getattr(sport, "name", "")),
            "tip": "Add a relevant hashtag, interest, sport, or topic.",
        },
        {
            "label": "Image alt text",
            "passed": alt_text_complete,
            "tip": "Describe each image with concise, useful alt text.",
        },
    ]
    score = round(sum(check["passed"] for check in checks) * 100 / len(checks))
    return {
        "score": score,
        "checks": checks,
        "keyword_suggestions": keyword_suggestions[:5],
        "word_count": body_word_count,
    }
