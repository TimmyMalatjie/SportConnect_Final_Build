from django.core.management.base import BaseCommand

from payments.services import expire_subscriptions


class Command(BaseCommand):
    help = "Mark subscriptions whose paid period has ended as expired."

    def handle(self, *args, **options):
        count = expire_subscriptions()
        self.stdout.write(
            self.style.SUCCESS(f"Expired {count} subscriptions")
        )
