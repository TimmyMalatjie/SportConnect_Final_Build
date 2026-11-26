import logging

from celery import shared_task

from .services import aggregate_daily_metrics

logger = logging.getLogger("sportconnect.analytics")


@shared_task
def record_daily_metrics_task(metric_date=None):
    metrics = aggregate_daily_metrics(metric_date)
    logger.info("recorded daily metrics: %s", metrics)
    return metrics
