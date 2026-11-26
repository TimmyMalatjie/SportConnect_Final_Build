from django.contrib.auth import get_user_model
from django.db.models.signals import post_save
from django.dispatch import receiver

from core.seo import unique_slug
from .models import Profile

User = get_user_model()


@receiver(post_save, sender=User)
def handle_user_created(sender, instance, created, **kwargs):
    if created:
        profile = Profile(user=instance)
        profile.slug = unique_slug(profile, instance.username.replace("_", "-"))
        profile.save()
