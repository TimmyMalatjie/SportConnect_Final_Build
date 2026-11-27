import logging
import secrets
from datetime import datetime, timezone as dt_timezone

from django.utils import timezone

from .models import (
    DailyActivitySummary,
    ImportedActivity,
    RecoveryMetric,
    SleepRecord,
    WearableConnection,
    WearableSyncRun,
    WearableWebhookEvent,
)
from .providers import get_wearable_client
from .providers.garmin import GarminClient, GarminError, map_garmin_activity
from .providers.strava import StravaClient, StravaError, map_strava_activity

logger = logging.getLogger("sportconnect.wearables")

_ACTIVITY_MAPPERS = {
    WearableConnection.Provider.STRAVA: map_strava_activity,
    WearableConnection.Provider.GARMIN: map_garmin_activity,
}


def _oauth_client(provider):
    """Return the provider's OAuth-capable client class instance."""
    if provider == WearableConnection.Provider.STRAVA:
        return StravaClient()
    if provider == WearableConnection.Provider.GARMIN:
        return GarminClient()
    return None


def _oauth_error(provider):
    if provider == WearableConnection.Provider.STRAVA:
        return StravaError
    if provider == WearableConnection.Provider.GARMIN:
        return GarminError
    return ValueError


def _redirect_uri(request, path="/wearables/oauth/callback/"):
    try:
        return request.build_absolute_uri(path)
    except Exception:
        return path


def get_oauth_authorize_url(provider, request=None, state=None):
    """Return (authorize_url, state) for providers with real OAuth, else (None, state)."""
    state = state or secrets.token_urlsafe(12)
    client = _oauth_client(provider)
    if client is None or not getattr(client, "configured", False):
        return None, state
    url = client.authorize_url(
        _redirect_uri(request) if request is not None else "",
        state,
    )
    return url, state


def connect_wearable_oauth(user, provider, code):
    """Complete an OAuth code exchange and store the connection."""
    client = _oauth_client(provider)
    if client is None:
        raise ValueError(f"OAuth is not supported for provider '{provider}'.")
    if not client.configured:
        raise _oauth_error(provider)(
            f"{provider.title()} credentials are not configured."
        )
    data = client.exchange_code(code)
    if provider == WearableConnection.Provider.STRAVA:
        athlete = data.get("athlete") or {}
        external_id = str(athlete.get("id") or data.get("athlete_id") or "")
    else:
        external_id = str(data.get("user_id") or data.get("userId") or "")
    if not external_id:
        raise _oauth_error(provider)(
            f"{provider.title()} did not return a user id."
        )
    expires_at = (
        datetime.fromtimestamp(data["expires_at"], tz=dt_timezone.utc)
        if data.get("expires_at")
        else None
    )
    if expires_at is None and data.get("expires_in"):
        expires_at = timezone.now() + timezone.timedelta(
            seconds=int(data["expires_in"])
        )
    connection, _ = WearableConnection.objects.update_or_create(
        user=user,
        provider=provider,
        external_id=external_id,
        defaults={
            "status": WearableConnection.Status.CONNECTED,
            "access_token": data.get("access_token", ""),
            "refresh_token": data.get("refresh_token", ""),
            "token_expires_at": expires_at,
        },
    )
    return connection


def connect_wearable_stub(user, provider, external_id=None):
    """Dev/test fallback connection with clearly-marked stub credentials."""
    external_id = external_id or f"stub-{provider}-{user.pk}"
    connection, _ = WearableConnection.objects.update_or_create(
        user=user,
        provider=provider,
        external_id=external_id,
        defaults={
            "status": WearableConnection.Status.CONNECTED,
            "access_token": f"stub-access-{secrets.token_hex(8)}",
            "refresh_token": f"stub-refresh-{secrets.token_hex(8)}",
            "token_expires_at": timezone.now() + timezone.timedelta(days=30),
        },
    )
    return connection


def disconnect_wearable(connection):
    connection.disconnect()
    return connection


def set_activity_auto_post(connection, enabled):
    connection.auto_post_activities = bool(enabled)
    connection.save(update_fields=["auto_post_activities", "updated_at"])
    return connection


def _is_stub_connection(connection):
    return (connection.access_token or "").startswith("stub-")


def _import_provider_activities(connection, client, run):
    since = connection.last_synced_at
    activities = client.fetch_activities(since=since)
    mapper = _ACTIVITY_MAPPERS.get(connection.provider)
    if mapper is None:
        mapper = map_strava_activity
    imported = 0
    created_activities = []
    for activity in activities:
        mapped = mapper(activity)
        if not mapped["external_id"] or not mapped["started_at"]:
            continue
        obj, created = ImportedActivity.objects.update_or_create(
            connection=connection,
            external_id=mapped["external_id"],
            defaults=mapped,
        )
        imported += int(created)
        if created:
            _attach_activity_streams(connection, client, obj)
            _record_activity_metrics(connection.user, obj)
            created_activities.append(obj)
    return imported, created_activities


def _attach_activity_streams(connection, client, activity):
    """Fetch GPS/HR streams for a newly imported Strava activity.

    Failures are swallowed — streams are best-effort enrichment and must
    never fail a sync run.
    """
    if connection.provider != WearableConnection.Provider.STRAVA:
        return
    if _is_stub_connection(connection):
        return
    try:
        from .providers.strava import simplify_activity_streams

        streams = client.fetch_streams(activity.external_id)
        simplified = simplify_activity_streams(streams)
        if simplified:
            activity.gps_route = simplified
            activity.save(update_fields=["gps_route", "updated_at"])
    except Exception:
        logger.exception(
            "stream fetch failed for activity %s", activity.external_id
        )


def _record_activity_metrics(user, activity):
    """Write pace/distance metrics into the athlete's PerformanceMetric log."""
    try:
        from athletes.models import PerformanceMetric, PerformanceMetricType

        profile = getattr(user, "profile", None)
        if profile is None or not activity.distance_m or not activity.duration_seconds:
            return
        km = float(activity.distance_m) / 1000
        if km <= 0:
            return
        pace_seconds = activity.duration_seconds / km
        metric_date = activity.started_at.date()
        for name, unit, value in (
            ("avg_pace", "s/km", round(pace_seconds, 1)),
            ("distance", "km", round(km, 3)),
            ("duration", "seconds", activity.duration_seconds),
        ):
            metric_type, _ = PerformanceMetricType.objects.get_or_create(
                name=name,
                defaults={"unit": unit, "category": "endurance"},
            )
            PerformanceMetric.objects.update_or_create(
                profile=profile,
                metric_type=metric_type,
                recorded_on=metric_date,
                defaults={"value": value, "unit": unit, "source": "strava"},
            )
    except Exception:
        logger.exception("activity metric recording failed for %s", activity.pk)


def _as_list(payload):
    """Normalize provider payloads that may be a list or {key: [records]}."""
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for value in payload.values():
            if isinstance(value, list):
                return value
    return []


def _first_key(record, *keys):
    for key in keys:
        value = record.get(key)
        if value is not None:
            return value
    return None


def _record_date(record, *keys):
    raw = _first_key(record, *keys)
    if raw is None:
        return None
    if isinstance(raw, str):
        try:
            return datetime.fromisoformat(raw.replace("Z", "+00:00")).date()
        except ValueError:
            try:
                return datetime.strptime(raw[:10], "%Y-%m-%d").date()
            except ValueError:
                return None
    if hasattr(raw, "date"):
        return raw.date() if hasattr(raw, "year") else raw
    return None


def _import_provider_wellness(connection, client):
    """Import sleep, recovery (HRV) and daily summaries when the provider
    exposes them. Payload shapes vary by partner API; mapping is defensive
    and skips records it cannot parse."""
    user = connection.user
    since = connection.last_synced_at

    for record in _as_list(client.fetch_daily_summaries(since=since)):
        if not isinstance(record, dict):
            continue
        day = _record_date(record, "calendarDate", "date", "summaryDate")
        if day is None:
            continue
        active_seconds = _first_key(record, "activeTimeInSeconds")
        active_minutes = (
            int(active_seconds / 60)
            if active_seconds
            else int(_first_key(record, "moderateIntensityMinutes") or 0)
        )
        DailyActivitySummary.objects.update_or_create(
            user=user,
            date=day,
            defaults={
                "steps": _first_key(record, "steps", "totalSteps") or 0,
                "distance_m": _first_key(
                    record, "distanceInMeters", "distance", "totalDistance"
                )
                or 0,
                "calories": _first_key(
                    record, "totalKilocalories", "calories", "activeKilocalories"
                )
                or 0,
                "active_minutes": active_minutes,
            },
        )

    for record in _as_list(client.fetch_sleep_records(since=since)):
        if not isinstance(record, dict):
            continue
        day = _record_date(
            record, "sleepCalendarDate", "calendarDate", "date"
        )
        if day is None:
            continue
        duration = _first_key(
            record, "totalSleepTimeInSeconds", "durationInSeconds",
            "sleepTimeSeconds", "duration_seconds",
        )
        SleepRecord.objects.update_or_create(
            user=user,
            recorded_on=day,
            defaults={
                "duration_minutes": int(duration / 60) if duration else None,
                "quality": _first_key(
                    record, "sleepScore", "sleep_score", "quality"
                ),
            },
        )

    for record in _as_list(client.fetch_recovery_metrics(since=since)):
        if not isinstance(record, dict):
            continue
        day = _record_date(record, "calendarDate", "date", "summaryDate")
        if day is None:
            continue
        hrv = _first_key(
            record,
            "lastNightAvg",
            "hrvValue",
            "averageHrv",
            "avgHrvMs",
            "hrv",
            "value",
        )
        if hrv is None:
            continue
        RecoveryMetric.objects.update_or_create(
            user=user,
            metric="hrv",
            recorded_on=day,
            defaults={"value": hrv, "unit": "ms"},
        )
        resting = _first_key(
            record, "restingHeartRate", "resting_hr", "rhr"
        )
        if resting is not None:
            RecoveryMetric.objects.update_or_create(
                user=user,
                metric="resting_hr",
                recorded_on=day,
                defaults={"value": resting, "unit": "bpm"},
            )


def share_imported_activity(user, activity):
    """Publish an imported activity to the user's feed as a training update."""
    from posts.models import Post
    from posts.services import publish_post

    mins = int((activity.duration_seconds or 0) / 60)
    label = activity.activity_type.replace("_", " ").title()
    if activity.name:
        label += f" — {activity.name}"
    stats = []
    metrics = []
    if mins:
        stats.append(f"{mins} min")
        metrics.append({"label": "Time", "value": activity.duration_seconds, "unit": "seconds"})
    if activity.distance_m:
        stats.append(f"{float(activity.distance_m):.1f} m")
        metrics.append(
            {
                "label": "Distance",
                "value": round(float(activity.distance_m) / 1000, 2),
                "unit": "kilometers",
            }
        )
    if activity.calories:
        stats.append(f"{activity.calories} kcal")
        metrics.append({"label": "Calories", "value": activity.calories, "unit": "kcal"})
    if activity.average_heart_rate:
        metrics.append(
            {"label": "Avg HR", "value": activity.average_heart_rate, "unit": "bpm"}
        )
    body = label + (" · " + " · ".join(stats) if stats else "")
    body += f"\n\n_{activity.started_at:%d %b %Y} via {activity.connection.get_provider_display()}_"
    post = Post.objects.create(
        author=user,
        body=body,
        post_type=Post.PostType.TRAINING_UPDATE,
        status=Post.Status.DRAFT,
        metrics=metrics,
    )
    return publish_post(post)


def fan_out_imported_activities(connection, activities):
    """Propagate newly imported activities to athletes, challenges and feed.

    Downstream failures are logged and swallowed so a sync run never fails
    because of a consumer app.
    """
    user = connection.user
    provider = connection.get_provider_display()
    by_date = {}
    for activity in activities:
        by_date.setdefault(activity.started_at.date(), []).append(activity)

    for activity_date, day_activities in by_date.items():
        try:
            _record_daily_training_load(user, day_activities, provider, activity_date)
        except Exception:
            logger.exception("training load snapshot failed for user %s", user.pk)
        try:
            _sync_challenge_entries(user, activity_date)
        except Exception:
            logger.exception("challenge sync failed for user %s", user.pk)
        try:
            from gamification.services import update_streak

            update_streak(user, activity_on=activity_date)
        except Exception:
            logger.exception("streak update failed for user %s", user.pk)

    if connection.auto_post_activities:
        for activity in activities:
            if activity.duration_seconds is None and activity.distance_m is None:
                continue
            try:
                share_imported_activity(user, activity)
            except Exception:
                logger.exception(
                    "auto-post failed for activity %s", activity.pk
                )


def _record_daily_training_load(user, activities, provider, activity_date):
    """Aggregate a day's imported activities into one TrainingLoadSnapshot."""
    from athletes.services import record_training_load_snapshot

    total_seconds = sum(a.duration_seconds or 0 for a in activities)
    total_km = sum(
        float(a.distance_m or 0) for a in activities
    ) / 1000
    if total_seconds:
        value = round(total_seconds / 60, 2)
        unit = "minutes"
    elif total_km:
        value = round(total_km, 2)
        unit = "kilometers"
    else:
        return
    profile = getattr(user, "profile", None)
    if profile is None:
        return
    record_training_load_snapshot(
        profile,
        value,
        unit=unit,
        source=provider,
        recorded_on=activity_date,
    )


def _sync_challenge_entries(user, activity_date):
    """Run wearable->challenge import for every joined participation."""
    from challenges.models import ChallengeParticipation
    from challenges.services import sync_entries_from_wearables

    participations = ChallengeParticipation.objects.filter(
        user=user, status=ChallengeParticipation.Status.JOINED
    ).select_related("challenge")
    for participation in participations:
        sync_entries_from_wearables(
            user, participation.challenge, participation
        )


def run_sync_for_connection(connection):
    run = WearableSyncRun.objects.create(connection=connection)
    run.start()
    created_activities = []
    try:
        client = get_wearable_client(connection.provider, connection)
        if client is None or _is_stub_connection(connection):
            # Stub path: one synthetic record so the flow is exercisable offline.
            activity, created = ImportedActivity.objects.get_or_create(
                connection=connection,
                external_id=f"sync-{run.pk}",
                defaults={
                    "activity_type": "workout",
                    "started_at": timezone.now(),
                    "distance_m": "0",
                },
            )
            if created:
                created_activities.append(activity)
            imported = 1
        else:
            imported, created_activities = _import_provider_activities(
                connection, client, run
            )
            try:
                _import_provider_wellness(connection, client)
            except Exception:
                logger.exception(
                    "wellness import failed for connection %s", connection.pk
                )
        run.succeed(activities_imported=imported)
        connection.mark_synced()
    except Exception as exc:
        run.fail(str(exc))
        connection.status = WearableConnection.Status.ERROR
        connection.save(update_fields=["status", "updated_at"])
    if created_activities:
        try:
            fan_out_imported_activities(connection, created_activities)
        except Exception:
            logger.exception(
                "activity fan-out failed for connection %s", connection.pk
            )
    return run


def run_sync_for_user(user):
    runs = []
    for connection in WearableConnection.objects.filter(user=user, status=WearableConnection.Status.CONNECTED):
        runs.append(run_sync_for_connection(connection))
    return runs


def run_sync_for_all():
    runs = []
    for connection in WearableConnection.objects.filter(status=WearableConnection.Status.CONNECTED):
        runs.append(run_sync_for_connection(connection))
    return runs


def record_webhook_event(provider, external_id, event_type, payload=None):
    obj, created = WearableWebhookEvent.objects.get_or_create(
        provider=provider,
        external_id=external_id,
        defaults={"event_type": event_type, "payload": payload or {}},
    )
    if not created and not obj.is_processed:
        obj.event_type = event_type
        obj.payload = payload or {}
        obj.save(update_fields=["event_type", "payload", "updated_at"])
    return obj


def _process_strava_webhook(event):
    """Apply a stored Strava webhook event to imported activities."""
    payload = event.payload or {}
    object_type = payload.get("object_type")
    aspect_type = payload.get("aspect_type")
    object_id = payload.get("object_id")
    owner_id = payload.get("owner_id")

    connection = WearableConnection.objects.filter(
        provider=WearableConnection.Provider.STRAVA,
        external_id=str(owner_id),
        status=WearableConnection.Status.CONNECTED,
    ).first()
    if connection is None or _is_stub_connection(connection):
        return

    if object_type == "activity":
        if aspect_type == "delete":
            ImportedActivity.objects.filter(
                connection=connection, external_id=str(object_id)
            ).delete()
            return
        client = StravaClient(connection=connection)
        try:
            activity = client.fetch_activity(object_id)
        except Exception:
            return
        mapped = map_strava_activity(activity)
        if mapped["external_id"] and mapped["started_at"]:
            obj, created = ImportedActivity.objects.update_or_create(
                connection=connection,
                external_id=mapped["external_id"],
                defaults=mapped,
            )
            if created:
                try:
                    fan_out_imported_activities(connection, [obj])
                except Exception:
                    logger.exception(
                        "webhook fan-out failed for activity %s", obj.pk
                    )


def _process_webhook_event(event):
    if event.is_processed:
        return event
    try:
        if event.provider == WearableConnection.Provider.STRAVA:
            _process_strava_webhook(event)
    except Exception as exc:
        event.payload = {**(event.payload or {}), "_error": str(exc)}
    event.is_processed = True
    event.save(update_fields=["is_processed", "payload", "updated_at"])
    return event


def process_webhook_events(limit=50):
    processed = 0
    qs = WearableWebhookEvent.objects.filter(is_processed=False)[:limit]
    for event in qs:
        _process_webhook_event(event)
        processed += 1
    return processed


# ---------------------------------------------------------------------------
# Strava push-subscription management (app-level, staff-only)
# ---------------------------------------------------------------------------

STRAVA_PUSH_SUBSCRIPTIONS_URL = "https://www.strava.com/api/v3/push_subscriptions"


def strava_subscription_configured():
    client = StravaClient()
    return client.configured


def _strava_subscription_params():
    import os

    return {
        "client_id": os.environ.get("SPORTCONNECT_STRAVA_CLIENT_ID", ""),
        "client_secret": os.environ.get("SPORTCONNECT_STRAVA_CLIENT_SECRET", ""),
    }


def list_strava_subscriptions():
    """Return the app's current Strava push subscriptions."""
    if not strava_subscription_configured():
        raise StravaError("Strava credentials are not configured.")
    from .providers.http import request_with_backoff

    response = request_with_backoff(
        "GET",
        STRAVA_PUSH_SUBSCRIPTIONS_URL,
        params=_strava_subscription_params(),
        timeout=15,
    )
    response.raise_for_status()
    return response.json()


def create_strava_subscription(callback_url, verify_token):
    """Register a Strava push subscription for activity events."""
    if not strava_subscription_configured():
        raise StravaError("Strava credentials are not configured.")
    from .providers.http import request_with_backoff

    response = request_with_backoff(
        "POST",
        STRAVA_PUSH_SUBSCRIPTIONS_URL,
        data={
            **_strava_subscription_params(),
            "callback_url": callback_url,
            "verify_token": verify_token,
        },
        timeout=15,
    )
    response.raise_for_status()
    return response.json()


def delete_strava_subscription(subscription_id):
    """Remove a Strava push subscription by id."""
    if not strava_subscription_configured():
        raise StravaError("Strava credentials are not configured.")
    from .providers.http import request_with_backoff

    response = request_with_backoff(
        "DELETE",
        f"{STRAVA_PUSH_SUBSCRIPTIONS_URL}/{subscription_id}",
        params=_strava_subscription_params(),
        timeout=15,
    )
    response.raise_for_status()
    return True
