class BaseWearableClient:
    """Shared interface for wearable/music provider integrations.

    Provider modules (strava.py, garmin.py, ...) subclass this and implement
    the methods below. No live API calls are made until credentials are
    configured via SPORTCONNECT_<PROVIDER>_* environment variables.
    """

    provider = ""

    def __init__(self, connection=None):
        self.connection = connection

    def fetch_activities(self, since=None):
        raise NotImplementedError

    def fetch_daily_summaries(self, since=None):
        raise NotImplementedError

    def fetch_sleep_records(self, since=None):
        raise NotImplementedError

    def fetch_recovery_metrics(self, since=None):
        raise NotImplementedError