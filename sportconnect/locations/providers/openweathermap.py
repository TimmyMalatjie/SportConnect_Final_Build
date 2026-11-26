"""OpenWeatherMap provider (requires SPORTCONNECT_OPENWEATHER_API_KEY)."""

import logging

import requests
from django.conf import settings

from .base import BaseWeatherProvider

logger = logging.getLogger("sportconnect.locations")

CURRENT_URL = "https://api.openweathermap.org/data/2.5/weather"
ALERTS_URL = "https://api.openweathermap.org/data/3.0/onecall"
TIMEOUT_SECONDS = 10

_CONDITION_MAP = {
    "Thunderstorm": "Thunderstorm",
    "Drizzle": "Drizzle",
    "Rain": "Rain",
    "Snow": "Snow",
    "Mist": "Mist",
    "Smoke": "Smoke",
    "Haze": "Haze",
    "Dust": "Dust",
    "Fog": "Fog",
    "Sand": "Sand",
    "Ash": "Ash",
    "Squall": "Squall",
    "Tornado": "Tornado",
    "Clear": "Clear",
    "Clouds": "Cloudy",
}

_SEVERITY_RANK = {"minor": "info", "moderate": "warning", "severe": "danger", "extreme": "danger"}


class OpenWeatherMapWeatherProvider(BaseWeatherProvider):
    name = "openweathermap"

    def __init__(self):
        self.api_key = getattr(settings, "SPORTCONNECT_OPENWEATHER_API_KEY", "")

    def _get(self, url, params):
        params = dict(params, appid=self.api_key, units="metric")
        response = requests.get(url, params=params, timeout=TIMEOUT_SECONDS)
        response.raise_for_status()
        return response.json()

    def fetch_current(self, latitude, longitude):
        if not self.api_key:
            raise RuntimeError(
                "SPORTCONNECT_OPENWEATHER_API_KEY is not configured."
            )
        data = self._get(
            CURRENT_URL, {"lat": latitude, "lon": longitude}
        )
        weather = (data.get("weather") or [{}])[0]
        main = data.get("main") or {}
        wind = data.get("wind") or {}
        condition = _CONDITION_MAP.get(
            weather.get("main", ""), weather.get("description", "Conditions updated")
        )

        alerts = []
        try:
            alert_data = self._get(
                ALERTS_URL,
                {
                    "lat": latitude,
                    "lon": longitude,
                    "exclude": "current,minutely,hourly,daily",
                },
            )
            for alert in alert_data.get("alerts") or []:
                alerts.append(
                    {
                        "title": alert.get("event", "Weather alert"),
                        "severity": _SEVERITY_RANK.get(
                            alert.get("severity", "moderate"), "warning"
                        ),
                        "description": alert.get("description", ""),
                    }
                )
        except Exception:
            logger.warning(
                "OpenWeatherMap alerts fetch failed for %s,%s",
                latitude,
                longitude,
                exc_info=True,
            )

        return {
            "temperature_c": main.get("temp"),
            "condition": condition,
            "alerts": alerts,
            "provider": self.name,
        }
