from django.core.management.base import BaseCommand

from messaging.services import purge_expired_messages


class Command(BaseCommand):
    help = "Soft-delete messages whose expires_at has passed."

    def handle(self, *args, **options):
        count = purge_expired_messages()
        self.stdout.write(self.style.SUCCESS(f"Purged {count} expired messages."))
