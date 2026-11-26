import logging

from celery import shared_task

from .services import publish_due_posts

logger = logging.getLogger("sportconnect.posts")


@shared_task
def publish_scheduled_posts_task():
    published = publish_due_posts()
    logger.info("published %s scheduled posts", published)
    return published
