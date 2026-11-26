from django.utils.text import slugify


def unique_slug(instance, value, field_name="slug"):
    max_length = instance._meta.get_field(field_name).max_length or 50
    fallback = instance._meta.model_name
    base = slugify(value or "") or fallback
    if base.isdigit():
        base = f"{fallback}-{base}"
    base = base[:max_length].strip("-") or fallback[:max_length]
    queryset = instance.__class__._default_manager.all()
    if instance.pk:
        queryset = queryset.exclude(pk=instance.pk)
    candidate = base
    suffix = 2
    while queryset.filter(**{field_name: candidate}).exists():
        ending = f"-{suffix}"
        candidate = f"{base[:max_length - len(ending)].rstrip('-')}{ending}"
        suffix += 1
    return candidate
