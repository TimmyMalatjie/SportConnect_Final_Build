from django.core.management.base import BaseCommand

from notifications.services import send_notification_digests


class Command(BaseCommand):
    help = "Email daily notification digests to users with recent notifications."

    def handle(self, *args, **options):
        count = send_notification_digests()
        self.stdout.write(
            self.style.SUCCESS(f"Sent {count} notification digests")
        )
