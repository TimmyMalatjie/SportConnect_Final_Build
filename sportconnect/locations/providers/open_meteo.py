"""Open-Meteo weather provider (no API key required)."""

import logging

import requests
from django.conf import settings

from .base import BaseWeatherProvider

logger = logging.getLogger("sportconnect.locations")

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
TIMEOUT_SECONDS = 10

# WMO weather interpretation codes -> human-readable condition.
WEATHER_CODES = {
    0: "Clear",
    1: "Mostly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Drizzle",
    55: "Heavy drizzle",
    56: "Freezing drizzle",
    57: "Heavy freezing drizzle",
    61: "Light rain",
    63: "Rain",
    65: "Heavy rain",
    66: "Freezing rain",
    67: "Heavy freezing rain",
    71: "Light snow",
    73: "Snow",
    75: "Heavy snow",
    77: "Snow grains",
    80: "Rain showers",
    81: "Heavy showers",
    82: "Violent showers",
    85: "Snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with hail",
    99: "Thunderstorm with heavy hail",
}

THUNDERSTORM_CODES = {95, 96, 99}
FREEZING_CODES = {56, 57, 66, 67}


def _derive_alerts(code, temperature_c, wind_speed_kmh):
    alerts = []
    if code in THUNDERSTORM_CODES:
        alerts.append(
            {
                "title": "Thunderstorm",
                "severity": "danger",
                "description": "Thunderstorms are forecast for this area. Consider postponing outdoor training.",
            }
        )
    elif code in FREEZING_CODES:
        alerts.append(
            {
                "title": "Freezing conditions",
                "severity": "warning",
                "description": "Freezing precipitation is forecast. Surfaces may be icy.",
            }
        )
    if wind_speed_kmh is not None and wind_speed_kmh >= 40:
        alerts.append(
            {
                "title": "High winds",
                "severity": "warning",
                "description": f"Wind speeds of {wind_speed_kmh:.0f} km/h are forecast.",
            }
        )
    if temperature_c is not None and temperature_c >= 38:
        alerts.append(
            {
                "title": "Extreme heat",
                "severity": "danger",
                "description": f"Temperatures near {temperature_c:.0f}°C are forecast. Train early or indoors.",
            }
        )
    return alerts


class OpenMeteoWeatherProvider(BaseWeatherProvider):
    name = "open_meteo"

    def fetch_current(self, latitude, longitude):
        params = {
            "latitude": latitude,
            "longitude": longitude,
            "current": "temperature_2m,weather_code,wind_speed_10m",
            "timezone": "auto",
        }
        response = requests.get(
            FORECAST_URL, params=params, timeout=TIMEOUT_SECONDS
        )
        response.raise_for_status()
        current = response.json().get("current") or {}
        code = current.get("weather_code")
        temperature_c = current.get("temperature_2m")
        wind_speed_kmh = current.get("wind_speed_10m")
        return {
            "temperature_c": temperature_c,
            "condition": WEATHER_CODES.get(code, "Conditions updated"),
            "alerts": _derive_alerts(code, temperature_c, wind_speed_kmh),
            "provider": self.name,
        }
