from django.core.management.base import BaseCommand
from django.utils import timezone

from moderation.models import Suspension


class Command(BaseCommand):
    help = "Deactivate suspensions whose end date has passed."

    def handle(self, *args, **options):
        now = timezone.now()
        count = Suspension.objects.filter(
            is_active=True, ends_at__isnull=False, ends_at__lte=now
        ).update(is_active=False, lifted_at=now)
        self.stdout.write(
            self.style.SUCCESS(f"Deactivated {count} expired suspensions")
        )
