"""
Signal receivers that fire send_notification() for every real-time alert type.
Each receiver is intentionally thin: resolve the recipient(s), build a short
title, then delegate to the single entry point in services.py.
"""
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Notification
from .services import send_notification


# ── Follows ──────────────────────────────────────────────────────────────────

@receiver(post_save, sender="connections.Follow")
def on_follow(sender, instance, created, **kwargs):
    if not created:
        return
    from django.contrib.auth import get_user_model
    User = get_user_model()
    # Follow.target may be a User or any other object; only notify User targets.
    target = instance.target
    if not isinstance(target, User):
        return
    send_notification(
        recipient=target,
        actor=instance.user,
        kind=Notification.Kind.FOLLOW,
        title=f"{instance.user.get_full_name() or instance.user.username} started following you.",
        content_object=instance,
    )


# ── Connection requests ───────────────────────────────────────────────────────

@receiver(post_save, sender="connections.ConnectionRequest")
def on_connection_request(sender, instance, created, **kwargs):
    if not created:
        return
    send_notification(
        recipient=instance.recipient,
        actor=instance.sender,
        kind=Notification.Kind.CONNECTION,
        title=f"{instance.sender.get_full_name() or instance.sender.username} sent you a connection request.",
        content_object=instance,
    )


# ── Training partner requests ─────────────────────────────────────────────────

@receiver(post_save, sender="connections.TrainingPartnerRequest")
def on_training_partner_request(sender, instance, created, **kwargs):
    if not created:
        return
    send_notification(
        recipient=instance.recipient,
        actor=instance.requester,
        kind=Notification.Kind.TRAINING_PARTNER,
        title=f"{instance.requester.get_full_name() or instance.requester.username} wants to train with you.",
        content_object=instance,
    )


# ── Reactions ─────────────────────────────────────────────────────────────────

@receiver(post_save, sender="posts.Reaction")
def on_reaction(sender, instance, created, **kwargs):
    if not created:
        return
    target = instance.target
    # Only notify when the target has an author/user field that differs from reactor.
    owner = getattr(target, "author", None) or getattr(target, "user", None)
    if owner is None or owner == instance.user:
        return
    send_notification(
        recipient=owner,
        actor=instance.user,
        kind=Notification.Kind.REACTION,
        title=f"{instance.user.get_full_name() or instance.user.username} reacted to your post.",
        content_object=target,
    )


# ── Comments ──────────────────────────────────────────────────────────────────

@receiver(post_save, sender="posts.Comment")
def on_comment(sender, instance, created, **kwargs):
    if not created:
        return
    target = instance.target
    owner = getattr(target, "author", None) or getattr(target, "user", None)
    if owner is None or owner == instance.author:
        return
    send_notification(
        recipient=owner,
        actor=instance.author,
        kind=Notification.Kind.COMMENT,
        title=f"{instance.author.get_full_name() or instance.author.username} commented on your post.",
        content_object=instance,
    )


# ── Shares (reposts) ──────────────────────────────────────────────────────────

@receiver(post_save, sender="posts.Post")
def on_share(sender, instance, created, **kwargs):
    if not created or instance.shared_post_id is None:
        return
    original_author = instance.shared_post.author
    if original_author == instance.author:
        return
    send_notification(
        recipient=original_author,
        actor=instance.author,
        kind=Notification.Kind.SHARE,
        title=f"{instance.author.get_full_name() or instance.author.username} shared your post.",
        content_object=instance.shared_post,
    )


# ── Challenge invites / participation ─────────────────────────────────────────

@receiver(post_save, sender="challenges.ChallengeParticipation")
def on_challenge_participation(sender, instance, created, **kwargs):
    if not created:
        return
    challenge = instance.challenge
    owner = challenge.owner
    if owner is None or owner == instance.user:
        return
    send_notification(
        recipient=owner,
        actor=instance.user,
        kind=Notification.Kind.CHALLENGE,
        title=f"{instance.user.get_full_name() or instance.user.username} joined your challenge \u201c{challenge.title}\u201d.",
        content_object=challenge,
        url=challenge.get_absolute_url(),
    )


# ── Event reminders (registration confirmed) ─────────────────────────────────

@receiver(post_save, sender="events.EventRegistration")
def on_event_registration(sender, instance, created, **kwargs):
    if not created:
        return
    event = instance.event
    send_notification(
        recipient=instance.user,
        actor=None,
        kind=Notification.Kind.EVENT,
        title=f"You're registered for \u201c{event.title}\u201d on {event.starts_at:%d %b %Y}.",
        content_object=event,
        url=event.get_absolute_url(),
    )


# ── Achievement milestones from people you follow ─────────────────────────────

@receiver(post_save, sender="profiles.Achievement")
def on_achievement(sender, instance, created, **kwargs):
    if not created:
        return
    from connections.models import Follow
    from django.contrib.auth import get_user_model
    from django.contrib.contenttypes.models import ContentType

    User = get_user_model()
    achiever = instance.profile.user
    ct = ContentType.objects.get_for_model(User)
    follower_ids = Follow.objects.filter(
        content_type=ct, object_id=achiever.pk
    ).values_list("user_id", flat=True)

    for follower in User.objects.filter(pk__in=follower_ids).exclude(pk=achiever.pk):
        send_notification(
            recipient=follower,
            actor=achiever,
            kind=Notification.Kind.ACHIEVEMENT,
            title=f"{achiever.get_full_name() or achiever.username} recorded a new achievement: {instance.title}.",
            content_object=instance,
        )


# ── Community announcements ───────────────────────────────────────────────────

@receiver(post_save, sender="communities.CommunityAnnouncement")
def on_community_announcement(sender, instance, created, **kwargs):
    if not created:
        return
    from communities.models import CommunityMembership
    from django.contrib.auth import get_user_model

    User = get_user_model()
    member_ids = CommunityMembership.objects.filter(
        community=instance.community,
        status=CommunityMembership.Status.ACTIVE,
    ).exclude(user=instance.author).values_list("user_id", flat=True)

    for member in User.objects.filter(pk__in=member_ids):
        send_notification(
            recipient=member,
            actor=instance.author,
            kind=Notification.Kind.COMMUNITY_ANNOUNCEMENT,
            title=f"New announcement in {instance.community.name}: \u201c{instance.title}\u201d",
            content_object=instance,
        )
