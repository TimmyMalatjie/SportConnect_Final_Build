from django.core.management.base import BaseCommand

from locations.services import sync_weather_snapshots


class Command(BaseCommand):
    help = "Refresh cached weather snapshots for all venues with coordinates."

    def add_arguments(self, parser):
        parser.add_argument(
            "--max-age-minutes",
            type=int,
            default=30,
            help="Skip venues whose latest snapshot is younger than this (default: 30).",
        )
        parser.add_argument(
            "--force",
            action="store_true",
            help="Refresh every venue regardless of snapshot age.",
        )

    def handle(self, *args, **options):
        max_age = 0 if options["force"] else options["max_age_minutes"]
        created = sync_weather_snapshots(max_age_minutes=max_age)
        self.stdout.write(
            self.style.SUCCESS(f"Created {created} weather snapshot(s).")
        )
