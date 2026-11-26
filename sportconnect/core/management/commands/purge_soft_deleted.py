from datetime import timedelta

from django.apps import apps
from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from core.models import SoftDeleteModel


class Command(BaseCommand):
    help = "Hard-delete soft-deleted rows past the retention period."

    def add_arguments(self, parser):
        parser.add_argument(
            "--days",
            type=int,
            default=settings.SOFT_DELETE_RETENTION_DAYS,
        )

    def handle(self, *args, **options):
        cutoff = timezone.now() - timedelta(days=options["days"])
        purged = 0
        for model in apps.get_models():
            if not (issubclass(model, SoftDeleteModel) and model is not SoftDeleteModel):
                continue
            deleted = model.all_objects.filter(deleted_at__lte=cutoff)
            count, _ = deleted.delete()
            purged += count
            if count:
                self.stdout.write(f"{model._meta.label}: {count} rows")
        self.stdout.write(self.style.SUCCESS(f"Purged {purged} soft-deleted rows"))
