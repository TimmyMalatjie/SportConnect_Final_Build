import re

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.contrib.contenttypes.models import ContentType
from django.db.models import F
from django.utils import timezone

from notifications.services import send_notification

from .models import Comment, Mention, Post, Reaction

User = get_user_model()
MENTION_RE = re.compile(r"@([A-Za-z0-9_.]+)")


def extract_mentioned_users(text):
    usernames = {m.group(1).lower() for m in MENTION_RE.finditer(text or "")}
    if not usernames:
        return User.objects.none()
    return User.objects.filter(username__in=usernames)


def create_mentions(author, target, extra_users=None):
    """Create Mention rows for @usernames in target.body plus explicitly tagged users."""
    users = set(extract_mentioned_users(getattr(target, "body", "")))
    users.update(extra_users or [])
    users.discard(author)
    content_type = ContentType.objects.get_for_model(target)
    for user in users:
        _, created = Mention.objects.get_or_create(
            author=author, mentioned=user,
            content_type=content_type, object_id=target.pk,
        )
        if created:
            send_notification(
                user, "mention",
                f"{author.username} mentioned you",
                actor=author, url=_target_url(target), content_object=target,
            )


def publish_due_posts():
    """Publish posts whose scheduled publish_at has arrived. Returns count."""
    from django.db import transaction
    from django.utils import timezone

    due_post_ids = Post.objects.filter(
        status=Post.Status.SCHEDULED,
        publish_at__lte=timezone.now(),
    ).order_by("publish_at").values_list("pk", flat=True)
    published_count = 0
    for post_id in due_post_ids.iterator():
        with transaction.atomic():
            post = Post.objects.select_for_update().filter(
                pk=post_id,
                status=Post.Status.SCHEDULED,
                publish_at__lte=timezone.now(),
            ).first()
            if post is not None:
                publish_post(post)
                published_count += 1
    return published_count


def publish_post(post):
    if post.status != Post.Status.PUBLISHED:
        post.mark_published()
        notify_hashtag_followers(post)
        create_mentions(post.author, post, post.tagged_users.all())
        from gamification.services import award_points

        award_points(post.author, 10, "Published a post", source=post)
    return post


def notify_hashtag_followers(post):
    from connections.models import Follow
    from notifications.models import Notification
    from taxonomy.models import Hashtag

    hashtag_ids = list(post.hashtags.values_list("pk", flat=True))
    if not hashtag_ids:
        return
    recipient_ids = (
        Follow.objects.filter(
            content_type=ContentType.objects.get_for_model(Hashtag),
            object_id__in=hashtag_ids,
        )
        .exclude(user=post.author)
        .values_list("user_id", flat=True)
        .distinct()
    )
    for recipient in User.objects.filter(pk__in=recipient_ids).iterator():
        if not Post.objects.visible_to(recipient).filter(pk=post.pk).exists():
            continue
        hashtag = post.hashtags.filter(pk__in=hashtag_ids).first()
        send_notification(
            recipient,
            Notification.Kind.TOPIC,
            f"New post in followed topic #{hashtag.name}",
            actor=post.author,
            url=post.get_absolute_url(),
            content_object=post,
        )


def archive_post(post):
    post.status = Post.Status.ARCHIVED
    post.publish_at = None
    post.is_featured = False
    post.save(
        update_fields=["status", "publish_at", "is_featured", "updated_at"]
    )
    return post


def soft_delete_post(post):
    post.soft_delete()
    return post


def _invalidate_taste(user):
    try:
        cache.delete(f"sc:taste:{user.pk}")
    except Exception:
        pass


def _bump_reaction_count(target, delta):
    if isinstance(target, Post):
        Post.objects.filter(pk=target.pk).update(
            reaction_count=F("reaction_count") + delta
        )
        target.refresh_from_db(fields=["reaction_count"])


def _target_url(target):
    get_url = getattr(target, "get_absolute_url", None)
    return get_url() if callable(get_url) else ""


def _notify_author(user, target, kind, title):
    author = getattr(target, "author", None) or getattr(target, "owner", None)
    if author and author != user:
        send_notification(
            author, kind, title, actor=user,
            url=_target_url(target), content_object=target,
        )


def react_to(user, target, reaction_type):
    """Toggle a reaction: same type removes it, otherwise creates it."""
    content_type = ContentType.objects.get_for_model(target)
    existing = Reaction.objects.filter(
        user=user,
        content_type=content_type,
        object_id=target.pk,
        reaction_type=reaction_type,
    ).first()
    if existing:
        existing.delete()
        _bump_reaction_count(target, -1)
        _invalidate_taste(user)
        return None
    reaction = Reaction.objects.create(
        user=user,
        content_type=content_type,
        object_id=target.pk,
        reaction_type=reaction_type,
    )
    _bump_reaction_count(target, 1)
    _invalidate_taste(user)
    _notify_author(
        user, target, "reaction",
        f"{user.username} reacted to your post",
    )
    return reaction


def add_comment(user, target, body, parent=None):
    from core.sanitize import sanitize_html

    comment = Comment.objects.create(
        author=user, target=target, body=sanitize_html(body), parent=parent
    )
    if isinstance(target, Post):
        Post.objects.filter(pk=target.pk).update(
            comment_count=F("comment_count") + 1
        )
        target.refresh_from_db(fields=["comment_count"])
    _invalidate_taste(user)
    _notify_author(
        user, target, "comment",
        f"{user.username} commented on your post",
    )
    return comment


def _comment_tree_size(comment):
    total = 1
    for reply in comment.replies.all():
        total += _comment_tree_size(reply)
    return total


def update_comment(comment, body):
    from core.sanitize import sanitize_html

    comment.body = sanitize_html(body)
    comment.edited_at = timezone.now()
    comment.save(update_fields=["body", "edited_at", "updated_at"])
    return comment


def delete_comment(comment):
    """Hard-delete a comment and its replies, keeping Post.comment_count in sync."""
    target = comment.target
    removed = _comment_tree_size(comment)
    if isinstance(target, Post):
        Post.objects.filter(pk=target.pk).update(
            comment_count=F("comment_count") - removed
        )
        target.refresh_from_db(fields=["comment_count"])
    _invalidate_taste(comment.author)
    comment.delete()
    return target
