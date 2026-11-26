"""Wearable provider client registry."""

from .base import BaseWearableClient
from .garmin import GarminClient
from .strava import StravaClient
from .stub import StubWearableClient

# Providers with a real API client.
_LIVE_CLIENTS = {
    "strava": StravaClient,
    "garmin": GarminClient,
}

# Providers registered as stubs: connections work, but no data is fetched
# until OAuth/program access is implemented.
_STUB_PROVIDERS = {
    "fitbit": StubWearableClient,
    "whoop": StubWearableClient,
    "apple_health": StubWearableClient,
}

_CLIENTS = {**_LIVE_CLIENTS, **_STUB_PROVIDERS}

# Providers with a live API client. Stub providers are accepted for
# offline/demo connections but return no data.
SUPPORTED_PROVIDERS = frozenset(_LIVE_CLIENTS)


def get_wearable_client(provider, connection=None):
    """Return a configured client for the provider, or None if unsupported."""
    client_cls = _CLIENTS.get(provider)
    if client_cls is None:
        return None
    return client_cls(connection=connection)


def is_provider_supported(provider):
    return provider in _CLIENTS
