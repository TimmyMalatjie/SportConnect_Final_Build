from django.core.management.base import BaseCommand

from locations.services import send_safety_advisories


class Command(BaseCommand):
    help = "Send safety advisories for upcoming team training sessions."

    def add_arguments(self, parser):
        parser.add_argument(
            "--hours",
            type=int,
            default=24,
            help="Look-ahead window in hours for session start times (default: 24).",
        )

    def handle(self, *args, **options):
        sent = send_safety_advisories(within_hours=options["hours"])
        self.stdout.write(
            self.style.SUCCESS(f"Sent {sent} safety advisory notification(s).")
        )
