"""Signal receivers that emit webhook events for API subscribers."""
from django.db.models.signals import post_save
from django.dispatch import receiver


def _queue(event_type, payload):
    from .services import queue_webhook_event
    queue_webhook_event(event_type, payload)


@receiver(post_save)
def queue_post_webhooks(sender, instance, created, update_fields=None, **kwargs):
    if sender._meta.label != "posts.Post":
        return
    if created:
        _queue("post.created", {
            "id": instance.pk,
            "author_id": instance.author_id,
            "post_type": instance.post_type,
        })
    elif update_fields and "status" in update_fields \
            and getattr(instance, "status", "") == "published":
        _queue("post.published", {"id": instance.pk})


@receiver(post_save)
def queue_event_webhooks(sender, instance, created, update_fields=None, **kwargs):
    if sender._meta.label != "events.event":
        return
    published = getattr(instance, "status", "") == "published"
    payload = {"id": instance.pk, "slug": getattr(instance, "slug", ""),
               "title": getattr(instance, "title", "")}
    if created and published:
        _queue("event.published", payload)
    elif update_fields and "status" in update_fields and published:
        _queue("event.published", payload)
