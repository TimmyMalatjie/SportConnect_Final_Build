"""Wearable provider client registry."""

from .base import BaseWearableClient
from .garmin import GarminClient
from .strava import StravaClient

_CLIENTS = {
    "strava": StravaClient,
    "garmin": GarminClient,
}

# Providers with a live API client. All other WearableConnection.Provider
# choices are accepted only as offline/demo (stub) connections.
SUPPORTED_PROVIDERS = frozenset(_CLIENTS)


def get_wearable_client(provider, connection=None):
    """Return a configured client for the provider, or None if unsupported."""
    client_cls = _CLIENTS.get(provider)
    if client_cls is None:
        return None
    return client_cls(connection=connection)


def is_provider_supported(provider):
    return provider in _CLIENTS
