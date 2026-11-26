from django import template
from django.conf import settings
from django.utils.safestring import mark_safe

from marketing.selectors import get_ad_for_slot

register = template.Library()


@register.inclusion_tag("marketing/partials/_ad_slot.html", takes_context=True)
def ad_slot(context, slot):
    """Render one targeted ad placement for the given slot, or nothing."""
    request = context.get("request")
    placement = get_ad_for_slot(request, slot) if request else None
    return {
        "placement": placement,
        "slot": slot,
        "request": request,
    }


@register.simple_tag
def adsense_head():
    """AdSense loader script for <head>; empty when AdSense is not configured."""
    client = getattr(settings, "ADSENSE_CLIENT", "")
    if not client:
        return ""
    return mark_safe(
        '<script async src="https://pagead2.googlesyndication.com/pagead/js/'
        f'adsbygoogle.js?client={client}" crossorigin="anonymous"></script>'
    )


@register.inclusion_tag("marketing/partials/_adsense_slot.html")
def adsense_slot():
    """Render an AdSense ad unit; empty when AdSense is not configured."""
    return {
        "client": getattr(settings, "ADSENSE_CLIENT", ""),
        "ad_slot": getattr(settings, "ADSENSE_SLOT", ""),
    }
