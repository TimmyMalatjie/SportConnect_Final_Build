"""Livestream provider abstraction.

Each provider knows how to provision a broadcast for a LiveStream and how
to translate provider webhook events into SportConnect state changes.
Providers are selected per-stream via ``LiveStream.provider``; credentials
come from settings/env and are never stored on the model.
"""

from .base import BaseStreamProvider, get_stream_provider

__all__ = ["BaseStreamProvider", "get_stream_provider"]
