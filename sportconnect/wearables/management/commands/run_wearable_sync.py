from django.core.management.base import BaseCommand

from wearables.services import run_sync_for_all


class Command(BaseCommand):
    help = "Run wearable sync for all connected providers (stub)."

    def handle(self, *args, **options):
        runs = run_sync_for_all()
        self.stdout.write(self.style.SUCCESS(f"Ran {len(runs)} sync run(s)."))
