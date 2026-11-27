"""Garmin Health API client.

Credentials come from environment variables:
    SPORTCONNECT_GARMIN_CLIENT_ID
    SPORTCONNECT_GARMIN_CLIENT_SECRET
    SPORTCONNECT_GARMIN_API_BASE (optional, defaults to https://apis.garmin.com)

Garmin's Health API is a partner programme: ``configured`` is False until
credentials are issued, and callers fall back to the stub flow exactly like
Strava. Endpoint paths follow the published Wellness/Activity API surface;
verify against the current Garmin partner documentation before enabling in
production, as Garmin versions these endpoints.
"""

import os
from datetime import datetime, timedelta, timezone as dt_timezone
from urllib.parse import urlencode

import requests

from django.utils import timezone

from .base import BaseWearableClient

AUTHORIZE_URL = "https://healthapi.garmin.com/oauth-service/oauth/authorize"
TOKEN_URL = "https://healthapi.garmin.com/oauth-service/oauth/token"
DEFAULT_API_BASE = "https://apis.garmin.com"


class GarminError(Exception):
    pass


class GarminClient(BaseWearableClient):
    provider = "garmin"

    def __init__(self, connection=None, client_id=None, client_secret=None):
        super().__init__(connection)
        self.client_id = client_id or os.environ.get(
            "SPORTCONNECT_GARMIN_CLIENT_ID", ""
        )
        self.client_secret = client_secret or os.environ.get(
            "SPORTCONNECT_GARMIN_CLIENT_SECRET", ""
        )
        self.api_base = os.environ.get(
            "SPORTCONNECT_GARMIN_API_BASE", DEFAULT_API_BASE
        ).rstrip("/")

    @property
    def configured(self):
        return bool(self.client_id and self.client_secret)

    def is_stub_connection(self):
        token = getattr(self.connection, "access_token", "") or ""
        return token.startswith("stub-")

    # ── OAuth ────────────────────────────────────────────────────────────

    def authorize_url(self, redirect_uri, state):
        if not self.configured:
            raise GarminError("Garmin credentials are not configured.")
        return f"{AUTHORIZE_URL}?{urlencode({
            'client_id': self.client_id,
            'redirect_uri': redirect_uri,
            'response_type': 'code',
            'state': state,
        })}"

    def exchange_code(self, code):
        """Exchange an authorization code for tokens + user id."""
        if not self.configured:
            raise GarminError("Garmin credentials are not configured.")
        import base64

        basic = base64.b64encode(
            f"{self.client_id}:{self.client_secret}".encode()
        ).decode()
        response = requests.post(
            TOKEN_URL,
            data={
                "grant_type": "authorization_code",
                "code": code,
            },
            headers={"Authorization": f"Basic {basic}"},
            timeout=15,
        )
        response.raise_for_status()
        data = response.json()
        data["user_id"] = self._fetch_user_id(data.get("access_token", ""))
        return data

    def _fetch_user_id(self, access_token):
        if not access_token:
            return ""
        try:
            data = self._request("GET", "/wellness-api/rest/user/id", token=access_token)
            return str((data or {}).get("userId") or "")
        except Exception:
            return ""

    def refresh_access_token(self):
        connection = self.connection
        if connection is None or not connection.refresh_token:
            raise GarminError("No refresh token available.")
        import base64

        basic = base64.b64encode(
            f"{self.client_id}:{self.client_secret}".encode()
        ).decode()
        response = requests.post(
            TOKEN_URL,
            data={
                "grant_type": "refresh_token",
                "refresh_token": connection.refresh_token,
            },
            headers={"Authorization": f"Basic {basic}"},
            timeout=15,
        )
        response.raise_for_status()
        data = response.json()
        connection.access_token = data["access_token"]
        if data.get("refresh_token"):
            connection.refresh_token = data["refresh_token"]
        expires_in = data.get("expires_in")
        connection.token_expires_at = (
            timezone.now() + timedelta(seconds=int(expires_in))
            if expires_in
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
            raise GarminError("No access token available.")
        if (
            connection.token_expires_at
            and connection.token_expires_at
            <= timezone.now() + timedelta(seconds=60)
        ):
            self.refresh_access_token()
        return connection.access_token

    def _request(self, method, path, token=None, **kwargs):
        from .http import request_with_backoff

        response = request_with_backoff(
            method,
            f"{self.api_base}{path}",
            headers={"Authorization": f"Bearer {token or self._token()}"},
            timeout=15,
            **kwargs,
        )
        if response.status_code == 401 and token is None:
            self.refresh_access_token()
            response = request_with_backoff(
                method,
                f"{self.api_base}{path}",
                headers={"Authorization": f"Bearer {self._token()}"},
                timeout=15,
                **kwargs,
            )
        response.raise_for_status()
        return response.json()

    @staticmethod
    def _date_param(since):
        if since is None:
            return None
        return since.date().isoformat() if hasattr(since, "date") else str(since)

    def fetch_activities(self, since=None):
        params = {}
        start = self._date_param(since)
        if start:
            params["startDate"] = start
        return self._request("GET", "/wellness-api/rest/activities", params=params)

    def fetch_daily_summaries(self, since=None):
        params = {}
        start = self._date_param(since)
        if start:
            params["startDate"] = start
        return self._request("GET", "/wellness-api/rest/dailies", params=params)

    def fetch_sleep_records(self, since=None):
        params = {}
        start = self._date_param(since)
        if start:
            params["startDate"] = start
        return self._request("GET", "/wellness-api/rest/sleeps", params=params)

    def fetch_recovery_metrics(self, since=None):
        params = {}
        start = self._date_param(since)
        if start:
            params["startDate"] = start
        return self._request("GET", "/wellness-api/rest/hrv", params=params)


def map_garmin_activity(activity):
    """Map a Garmin activity payload to ImportedActivity field values."""
    summary = activity.get("summary") or activity
    activity_id = activity.get("activityId") or summary.get("activityId") or ""
    started_raw = summary.get("startTimeInSeconds") or summary.get("startTime") or ""
    started_at = None
    try:
        if started_raw:
            started_at = datetime.fromtimestamp(
                float(started_raw), tz=dt_timezone.utc
            )
    except (TypeError, ValueError):
        started_at = None

    duration = summary.get("durationInSeconds") or summary.get("duration")
    distance = summary.get("distanceInMeters") or summary.get("distance")
    calories = summary.get("activeKilocalories") or summary.get("calories")
    avg_hr = summary.get("averageHRInBeatsPerMinute") or summary.get("avgHeartRate")
    max_hr = summary.get("maxHRInBeatsPerMinute") or summary.get("maxHeartRate")

    return {
        "external_id": str(activity_id),
        "name": summary.get("activityName") or activity.get("activityName", ""),
        "activity_type": str(
            summary.get("activityType") or activity.get("activityType", "")
        ).lower().replace(" ", "_"),
        "started_at": started_at,
        "duration_seconds": duration,
        "distance_m": distance,
        "calories": int(calories) if calories is not None else None,
        "average_heart_rate": avg_hr,
        "max_heart_rate": max_hr,
    }
