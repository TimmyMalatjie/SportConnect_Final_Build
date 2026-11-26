from collections import defaultdict

from django.contrib.contenttypes.models import ContentType

from verification.models import VerificationRequest

from .models import Comment, Post, Reaction

MAX_REACTOR_PREVIEW = 3
MAX_COMMENT_PREVIEW = 2


def attach_feed_context(posts, user):
    """Batch-load per-post engagement data for feed card rendering.

    Returns {post_id: {"my_reactions": set, "reactors": [User], "top_comments": [Comment]}}
    plus "verified_authors": set of user ids with an approved identity verification.
    """
    posts = list(posts)
    post_ids = [post.pk for post in posts]
    context = {
        "verified_authors": _verified_author_ids(posts),
    }
    if not post_ids:
        return context

    post_ct = ContentType.objects.get_for_model(Post)
    reactions = Reaction.objects.filter(
        content_type=post_ct, object_id__in=post_ids
    ).select_related("user")

    my_reactions = defaultdict(set)
    reactors = defaultdict(list)
    if user.is_authenticated:
        for reaction in reactions.filter(user=user):
            my_reactions[reaction.object_id].add(reaction.reaction_type)
    for reaction in reactions.order_by("-created_at"):
        bucket = reactors[reaction.object_id]
        if len(bucket) < MAX_REACTOR_PREVIEW and all(
            reactor.user_id != reaction.user_id for reactor in bucket
        ):
            bucket.append(reaction)

    comments = (
        Comment.objects.filter(
            content_type=post_ct, object_id__in=post_ids, parent__isnull=True
        )
        .select_related("author")
        .order_by("created_at")
    )
    top_comments = defaultdict(list)
    for comment in comments:
        bucket = top_comments[comment.object_id]
        if len(bucket) < MAX_COMMENT_PREVIEW:
            bucket.append(comment)

    for post_id in post_ids:
        context[post_id] = {
            "my_reactions": my_reactions.get(post_id, set()),
            "reactors": reactors.get(post_id, []),
            "top_comments": top_comments.get(post_id, []),
        }
    return context


def _verified_author_ids(posts):
    author_ids = {post.author_id for post in posts}
    if not author_ids:
        return set()
    return set(
        VerificationRequest.objects.filter(
            user_id__in=author_ids,
            kind=VerificationRequest.Kind.IDENTITY,
            status=VerificationRequest.Status.APPROVED,
        ).values_list("user_id", flat=True)
    )
