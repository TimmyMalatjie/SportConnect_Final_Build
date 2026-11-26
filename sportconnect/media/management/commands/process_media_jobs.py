from django.core.management.base import BaseCommand

from media.services import process_pending_media_jobs


class Command(BaseCommand):
    help = "Process queued media uploads (dimensions, thumbnails, renditions)."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=100)

    def handle(self, *args, **options):
        jobs = process_pending_media_jobs(limit=options["limit"])
        self.stdout.write(
            self.style.SUCCESS(f"Processed {len(jobs)} media jobs")
        )
