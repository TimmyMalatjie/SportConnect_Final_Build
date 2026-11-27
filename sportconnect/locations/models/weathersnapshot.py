from django.db import models
from django.utils import timezone

from core.models import GeoTaggedModel, TimeStampedModel

from .venue import Venue


class WeatherSnapshot(TimeStampedModel, GeoTaggedModel):
    class Provider(models.TextChoices):
        OPEN_METEO = "open_meteo", "Open-Meteo"
        OPENWEATHERMAP = "openweathermap", "OpenWeatherMap"

    venue = models.ForeignKey(
        Venue,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="weather_snapshots",
    )
    recorded_at = models.DateTimeField(default=timezone.now)
    temperature_c = models.DecimalField(max_digits=5, decimal_places=1)
    condition = models.CharField(max_length=100)
    alerts = models.JSONField(default=list, blank=True)
    provider = models.CharField(max_length=30, blank=True, choices=Provider)

    class Meta:
        ordering = ["-recorded_at"]

    def __str__(self):
        return f"{self.temperature_c}°C {self.condition} at {self.recorded_at:%Y-%m-%d %H:%M}"
