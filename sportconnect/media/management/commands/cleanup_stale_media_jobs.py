from django.core.management.base import BaseCommand

from media.services import cleanup_stale_media


class Command(BaseCommand):
    help = "Fail stale media processing jobs and delete orphaned media assets."

    def add_arguments(self, parser):
        parser.add_argument(
            "--hours",
            type=int,
            default=24,
            help="Age in hours after which UPLOADED/PROCESSING jobs are failed (default: 24).",
        )
        parser.add_argument(
            "--days",
            type=int,
            default=30,
            help="Age in days after which unreferenced assets are deleted (default: 30).",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Report what would change without modifying data.",
        )

    def handle(self, *args, **options):
        result = cleanup_stale_media(
            hours=options["hours"],
            days=options["days"],
            dry_run=options["dry_run"],
        )
        verb = "Would fail/delete" if options["dry_run"] else "Failed/deleted"
        self.stdout.write(
            self.style.SUCCESS(
                f"{verb} {result['jobs_failed']} stale job(s) and "
                f"{result['assets_deleted']} orphan asset(s)."
            )
        )
