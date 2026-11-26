from django.core.management.base import BaseCommand

from privacy.services import cleanup_privacy_data


class Command(BaseCommand):
    help = "Expire ready data exports past their expiry and purge old audit log entries."

    def add_arguments(self, parser):
        parser.add_argument(
            "--audit-days", type=int, default=365,
            help="Audit log retention period in days (default: 365).",
        )

    def handle(self, *args, **options):
        result = cleanup_privacy_data(audit_days=options["audit_days"])
        self.stdout.write(self.style.SUCCESS(
            f"Expired {result['exports_expired']} data exports and deleted "
            f"{result['audit_deleted']} audit log entries older than "
            f"{options['audit_days']} days."
        ))
