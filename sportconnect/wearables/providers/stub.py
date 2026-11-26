"""Placeholder clients for providers without live API access yet.

These satisfy the provider registry honestly: connections can be created
and synced, but no data is fetched until real OAuth/program access is
implemented. ``configured`` is always False.
"""

from .base import BaseWearableClient


class StubWearableClient(BaseWearableClient):
    configured = False

    def fetch_activities(self, since=None):
        return []

    def fetch_daily_summaries(self, since=None):
        return []

    def fetch_sleep_records(self, since=None):
        return []

    def fetch_recovery_metrics(self, since=None):
        return []
