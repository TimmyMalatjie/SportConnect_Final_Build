from .base import BaseWeatherProvider
from .open_meteo import OpenMeteoWeatherProvider
from .openweathermap import OpenWeatherMapWeatherProvider

_PROVIDERS = {
    "open_meteo": OpenMeteoWeatherProvider,
    "openweathermap": OpenWeatherMapWeatherProvider,
}


def get_weather_provider(name=None):
    from django.conf import settings

    provider_name = name or getattr(
        settings, "SPORTCONNECT_WEATHER_PROVIDER", "open_meteo"
    )
    cls = _PROVIDERS.get(provider_name, OpenMeteoWeatherProvider)
    return cls()
