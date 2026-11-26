from django.core.management.base import BaseCommand

from bookings.services import send_booking_reminders


class Command(BaseCommand):
    help = "Send 24h reminders for upcoming confirmed bookings."

    def handle(self, *args, **options):
        sent = send_booking_reminders()
        self.stdout.write(self.style.SUCCESS(f"Sent {sent} booking reminders."))
