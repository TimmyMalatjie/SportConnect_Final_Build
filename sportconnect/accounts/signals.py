from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver

User = get_user_model()


def _sync_group(user):
    """Ensure the signup_role Group exists and is assigned.

    Additional roles granted via grant_role() are preserved — groups are
    additive, never cleared here.
    """
    if not user.signup_role:
        return
    group, _ = Group.objects.get_or_create(name=user.signup_role)
    if user.groups.filter(pk=group.pk).exists():
        return
    user.groups.add(group)


@receiver(post_save, sender=User)
def handle_user_created(sender, instance, created, **kwargs):
    if created:
        _sync_group(instance)


@receiver(pre_save, sender=User)
def handle_user_signup_role_changed(sender, instance, **kwargs):
    if instance.pk is None:
        return
    try:
        previous = User.objects.get(pk=instance.pk)
    except User.DoesNotExist:
        return
    if previous.signup_role != instance.signup_role:
        instance._sync_group_on_save = True


@receiver(post_save, sender=User)
def handle_user_signup_role_saved(sender, instance, created, **kwargs):
    if not created and getattr(instance, "_sync_group_on_save", False):
        _sync_group(instance)
