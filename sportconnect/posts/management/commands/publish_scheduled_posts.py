from django.core.management.base import BaseCommand

from posts.services import publish_due_posts


class Command(BaseCommand):
    help = "Publish posts whose scheduled time has arrived."

    def handle(self, *args, **options):
        published_count = publish_due_posts()
        self.stdout.write(
            self.style.SUCCESS(f"Published {published_count} scheduled post(s).")
        )
