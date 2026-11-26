from django.core.management.base import BaseCommand

from analytics.services import aggregate_daily_metrics


class Command(BaseCommand):
    help = "Aggregate platform activity into DailyMetric rows for a date (default: yesterday)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--date",
            dest="metric_date",
            default=None,
            help="Date to aggregate (YYYY-MM-DD). Defaults to yesterday.",
        )

    def handle(self, *args, **options):
        metric_date = options["metric_date"]
        if metric_date:
            from datetime import date

            try:
                metric_date = date.fromisoformat(metric_date)
            except ValueError:
                self.stderr.write(self.style.ERROR("Invalid date; use YYYY-MM-DD."))
                return
        metrics = aggregate_daily_metrics(metric_date)
        for name, value in metrics.items():
            self.stdout.write(f"{name}: {value}")
        self.stdout.write(self.style.SUCCESS("Daily metrics recorded"))
