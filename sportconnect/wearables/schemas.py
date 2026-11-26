"""Pydantic schemas for inbound wearable provider webhooks."""
from pydantic import BaseModel, ConfigDict


class StravaWebhookEvent(BaseModel):
    """Strava push-subscription event payload."""

    model_config = ConfigDict(extra="allow")

    object_type: str
    aspect_type: str
    object_id: int | str
    owner_id: int | str | None = None
    event_time: int | None = None
    subscription_id: int | None = None
    updates: dict = {}
