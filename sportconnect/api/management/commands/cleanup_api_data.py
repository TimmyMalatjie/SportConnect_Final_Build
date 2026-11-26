from django.core.management.base import BaseCommand

from api.services import cleanup_api_data


class Command(BaseCommand):
    help = "Delete old API usage logs and completed webhook deliveries."

    def add_arguments(self, parser):
        parser.add_argument(
            "--days", type=int, default=90,
            help="Retention period in days (default: 90).",
        )

    def handle(self, *args, **options):
        result = cleanup_api_data(days=options["days"])
        self.stdout.write(self.style.SUCCESS(
            f"Deleted {result['usage_logs_deleted']} usage logs and "
            f"{result['deliveries_deleted']} webhook deliveries older than "
            f"{options['days']} days."
        ))
