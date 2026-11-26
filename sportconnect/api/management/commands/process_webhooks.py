from django.core.management.base import BaseCommand

from api.services import process_pending_webhooks


class Command(BaseCommand):
    help = "Deliver pending webhook events to subscribed endpoints."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=100)

    def handle(self, *args, **options):
        count = process_pending_webhooks(limit=options["limit"])
        self.stdout.write(self.style.SUCCESS(f"Processed {count} webhook deliveries."))
