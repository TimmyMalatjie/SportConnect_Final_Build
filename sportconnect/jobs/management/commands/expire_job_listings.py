from django.core.management.base import BaseCommand

from jobs.services import expire_job_listings


class Command(BaseCommand):
    help = "Mark active job listings past their closing date as expired."

    def handle(self, *args, **options):
        count = expire_job_listings()
        self.stdout.write(
            self.style.SUCCESS(f"Expired {count} job listings")
        )
