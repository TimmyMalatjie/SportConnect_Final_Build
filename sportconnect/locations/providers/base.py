"""Base weather provider interface.

Providers return a normalized dict::

    {
        "temperature_c": float,
        "condition": str,
        "alerts": [{"title": str, "severity": "info|warning|danger", "description": str}],
        "provider": str,
    }
"""


class BaseWeatherProvider:
    name = "base"

    def fetch_current(self, latitude, longitude):
        """Return current weather for a coordinate pair."""
        raise NotImplementedError
