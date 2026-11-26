from django.core.management.base import BaseCommand

from notifications.services import deliver_pending_deliveries


class Command(BaseCommand):
    help = "Deliver pending notification deliveries (email, push, in-app)."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=200)

    def handle(self, *args, **options):
        result = deliver_pending_deliveries(limit=options["limit"])
        self.stdout.write(
            self.style.SUCCESS(
                "sent={sent} failed={failed} skipped={skipped}".format(**result)
            )
        )
