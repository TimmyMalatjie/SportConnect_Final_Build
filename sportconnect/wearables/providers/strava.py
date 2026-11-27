"""Strava API client.

Credentials come from environment variables:
    SPORTCONNECT_STRAVA_CLIENT_ID
    SPORTCONNECT_STRAVA_CLIENT_SECRET

No live calls are made when credentials are absent; ``configured`` is False
and callers should fall back to the stub flow.
"""

import os
from datetime import datetime, timedelta, timezone as dt_timezone
from urllib.parse import urlencode

import requests

from django.utils import timezone

from .base import BaseWearableClient

AUTHORIZE_URL = "https://www.strava.com/oauth/authorize"
TOKEN_URL = "https://www.strava.com/oauth/token"
API_BASE = "https://www.strava.com/api/v3"


class StravaError(Exception):
    pass


class StravaClient(BaseWearableClient):
    provider = "strava"

    def __init__(self, connection=None, client_id=None, client_secret=None):
        super().__init__(connection)
        self.client_id = client_id or os.environ.get(
            "SPORTCONNECT_STRAVA_CLIENT_ID", ""
        )
        self.client_secret = client_secret or os.environ.get(
            "SPORTCONNECT_STRAVA_CLIENT_SECRET", ""
        )

    @property
    def configured(self):
        return bool(self.client_id and self.client_secret)

    def is_stub_connection(self):
        token = getattr(self.connection, "access_token", "") or ""
        return token.startswith("stub-")

    # ── OAuth ────────────────────────────────────────────────────────────

    def authorize_url(self, redirect_uri, state):
        if not self.configured:
            raise StravaError("Strava credentials are not configured.")
        return f"{AUTHORIZE_URL}?{urlencode({
            'client_id': self.client_id,
            'redirect_uri': redirect_uri,
            'response_type': 'code',
            'approval_prompt': 'force',
            'state': state,
        })}"

    def exchange_code(self, code):
        """Exchange an authorization code for tokens + athlete profile."""
        if not self.configured:
            raise StravaError("Strava credentials are not configured.")
        response = requests.post(
            TOKEN_URL,
            data={
                "client_id": self.client_id,
                "client_secret": self.client_secret,
                "code": code,
                "grant_type": "authorization_code",
            },
            timeout=15,
        )
        response.raise_for_status()
        return response.json()

    def refresh_access_token(self):
        connection = self.connection
        if connection is None or not connection.refresh_token:
            raise StravaError("No refresh token available.")
        response = requests.post(
            TOKEN_URL,
            data={
                "client_id": self.client_id,
                "client_secret": self.client_secret,
                "refresh_token": connection.refresh_token,
                "grant_type": "refresh_token",
            },
            timeout=15,
        )
        response.raise_for_status()
        data = response.json()
        connection.access_token = data["access_token"]
        if data.get("refresh_token"):
            connection.refresh_token = data["refresh_token"]
        connection.token_expires_at = (
            datetime.fromtimestamp(data["expires_at"], tz=dt_timezone.utc)
            if data.get("expires_at")
            else None
        )
        connection.save(
            update_fields=[
                "access_token", "refresh_token", "token_expires_at", "updated_at"
            ]
        )
        return data

    # ── API ──────────────────────────────────────────────────────────────

    def _token(self):
        connection = self.connection
        if connection is None or not connection.access_token:
            raise StravaError("No access token available.")
        if (
            connection.token_expires_at
            and connection.token_expires_at
            <= timezone.now() + timedelta(seconds=60)
        ):
            self.refresh_access_token()
        return connection.access_token

    def _request(self, method, path, **kwargs):
        from .http import request_with_backoff

        response = request_with_backoff(
            method,
            f"{API_BASE}{path}",
            headers={"Authorization": f"Bearer {self._token()}"},
            timeout=15,
            **kwargs,
        )
        if response.status_code == 401:
            self.refresh_access_token()
            response = request_with_backoff(
                method,
                f"{API_BASE}{path}",
                headers={"Authorization": f"Bearer {self._token()}"},
                timeout=15,
                **kwargs,
            )
        response.raise_for_status()
        return response.json()

    def fetch_activities(self, since=None):
        params = {"per_page": 200}
        if since is not None:
            params["after"] = int(since.timestamp())
        return self._request("GET", "/athlete/activities", params=params)

    def fetch_activity(self, activity_id):
        return self._request("GET", f"/activities/{activity_id}")

    def fetch_streams(self, activity_id,
                      keys=("time", "latlng", "altitude", "heartrate")):
        """Fetch time-series streams for an activity (route, HR, altitude)."""
        return self._request(
            "GET",
            f"/activities/{activity_id}/streams",
            params={"keys": ",".join(keys), "key_by_type": "true"},
        )

    # Strava does not expose sleep/recovery/daily-summary endpoints.
    def fetch_daily_summaries(self, since=None):
        return []

    def fetch_sleep_records(self, since=None):
        return []

    def fetch_recovery_metrics(self, since=None):
        return []


def map_strava_activity(activity):
    """Map a Strava activity payload to ImportedActivity field values."""
    from datetime import timezone as dt_timezone

    started_raw = activity.get("start_date") or ""
    try:
        started_at = datetime.fromisoformat(started_raw.replace("Z", "+00:00"))
        if started_at.tzinfo is None:
            started_at = started_at.replace(tzinfo=dt_timezone.utc)
    except ValueError:
        started_at = None

    calories = None
    kilojoules = activity.get("kilojoules")
    if kilojoules:
        calories = int(round(float(kilojoules) / 4.184))

    return {
        "external_id": str(activity.get("id", "")),
        "name": activity.get("name", ""),
        "activity_type": activity.get("sport_type") or activity.get("type", ""),
        "started_at": started_at,
        "duration_seconds": activity.get("moving_time")
        or activity.get("elapsed_time"),
        "distance_m": activity.get("distance"),
        "calories": calories,
        "average_heart_rate": activity.get("average_heartrate"),
        "max_heart_rate": activity.get("max_heartrate"),
    }


def simplify_activity_streams(streams, max_points=600):
    """Reduce a Strava streams payload to a compact route + HR series.

    Returns ``{"route": [[lat, lng], ...], "heartrate": [...],
    "altitude": [...], "time": [...], "sample_count": n}`` or ``{}`` when
    the payload has no usable latlng stream.
    """
    if not isinstance(streams, dict):
        return {}
    latlng = next(
        (s.get("data") for s in streams.values()
         if isinstance(s, dict) and s.get("type") == "latlng"),
        None,
    )
    if not latlng:
        return {}

    def _series(stype):
        stream = next(
            (s for s in streams.values()
             if isinstance(s, dict) and s.get("type") == stype),
            None,
        )
        return stream.get("data") if stream else None

    def _downsample(values):
        if not values:
            return []
        if len(values) <= max_points:
            return list(values)
        stride = len(values) / max_points
        return [values[int(i * stride)] for i in range(max_points)]

    route = _downsample(latlng)
    heartrate = _downsample(_series("heartrate") or [])
    altitude = _downsample(_series("altitude") or [])
    times = _downsample(_series("time") or [])
    return {
        "route": [[p[0], p[1]] for p in route if len(p) >= 2],
        "heartrate": heartrate,
        "altitude": altitude,
        "time": times,
        "sample_count": len(latlng),
    }
