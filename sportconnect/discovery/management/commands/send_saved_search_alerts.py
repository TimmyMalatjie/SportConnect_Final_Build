from django.core.management.base import BaseCommand

from discovery.services import run_saved_search_alerts


class Command(BaseCommand):
    help = "Send notifications for saved searches with alerts enabled."

    def handle(self, *args, **options):
        sent = run_saved_search_alerts()
        self.stdout.write(self.style.SUCCESS(f"Sent {sent} saved-search alert notification(s)."))
