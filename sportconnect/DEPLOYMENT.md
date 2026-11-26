# SportConnect Deployment & Infrastructure

## Runtime services

| Service | Purpose | How to run (dev) |
|---------|---------|------------------|
| Django (WSGI) | HTTP | `python manage.py runserver` |
| Daphne (ASGI) | HTTP + WebSockets | `daphne -b 0.0.0.0 -p 8000 config.asgi:application` |
| Celery worker | Background tasks | `celery -A config worker -l info` |
| Celery beat | Periodic tasks | `celery -A config beat -l info` |
| Redis | Broker + channel layer + cache | `redis-server` |

Redis is required in every environment: it backs the Celery broker, the
Channels layer **and** the Django cache (`CACHES`), which the `/api/v1/`
rate limiter depends on. Tests override it with locmem/in-memory backends.

Production should run Daphne (or uvicorn) for ASGI so `/ws/conversations/<id>/`
WebSockets work; plain `runserver`/`gunicorn` WSGI will not serve them.

## Configuration

Settings are parsed with `django-environ` in `config/settings/base.py`.
`environ.Env.read_env()` loads `.env` automatically in all environments —
copy `.env.example` to `.env` for local development. Real environment
variables always take precedence over `.env` values.

- Passwords are hashed with Argon2 (`PASSWORD_HASHERS`); existing PBKDF2
  hashes verify and upgrade on next login.
- `LOGGING` emits JSON via `python-json-logger` in base/production;
  `config.settings.local` switches to plain-text console logs.
- Production adds WhiteNoise (`CompressedManifestStaticFilesStorage`) —
  run `python manage.py collectstatic` before deploy.

## Environment variables

Core:
- `DATABASE_URL` — e.g. `postgres://user:pass@host:5432/sportconnect` (falls back to SQLite)
- `SPORTCONNECT_SECRET_KEY` — required in production
- `REDIS_URL` — broker + channels (default `redis://localhost:6379/0`)
- `SPORTCONNECT_FERNET_KEY` — Fernet key for `EncryptedTextField` (wearable tokens, 2FA secrets). Generate: `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`. If unset, a key is derived from `SECRET_KEY` (fine for dev, set explicitly in prod).
- `SPORTCONNECT_CELERY_EAGER=1` — run tasks synchronously (tests/dev without a worker)

Storage:
- `SPORTCONNECT_S3_BUCKET` (+ `AWS_*`) — switches public media to S3-compatible storage. Private verification documents always use `PrivateMediaStorage` and are served via authorised views only.

Email:
- `EMAIL_BACKEND`, `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`, `DEFAULT_FROM_EMAIL`

Push:
- `SPORTCONNECT_PUSH_PROVIDER=expo` (default) + optional `SPORTCONNECT_EXPO_ACCESS_TOKEN`. Set `SPORTCONNECT_PUSH_PROVIDER=` to disable.

Payments: `SPORTCONNECT_PAYMENT_PROVIDER` (`stub`|`payfast`), `SPORTCONNECT_PAYFAST_*`.
Wearables: `SPORTCONNECT_STRAVA_CLIENT_ID/SECRET/WEBHOOK_VERIFY_TOKEN`.
Calendar/music feature flags: `SPORTCONNECT_GOOGLE_CALENDAR`, `SPORTCONNECT_SPOTIFY_CLIENT_ID/SECRET`.

## Scheduled tasks (Celery beat)

Defined in `config/settings/base.py::CELERY_BEAT_SCHEDULE`: notification delivery/digests, payment subscription expiry, job listing expiry, suspension deactivation, media processing + stale cleanup, wearable sync + webhook processing, scheduled post publishing, saved-search alerts, safety advisories, daily analytics metrics, soft-delete purge, privacy data cleanup, API data cleanup.

The same entry points remain available as management commands for manual runs.

## Database migrations

New migrations added for: encrypted wearable tokens (`wearables/0006`, `0007`),
encrypted 2FA secrets (`accounts/0005`, `0006`), removed `VerificationDocument.proof`
(`verification/0006`). Data migrations re-encrypt existing plaintext secrets.

## Backups, monitoring & disaster recovery

### PostgreSQL backups

- Enable **continuous WAL archiving / PITR** on the managed Postgres
  instance (e.g. AWS RDS automated backups + point-in-time recovery, or
  pgBackRest to S3). Target **RPO ≤ 5 minutes, RTO ≤ 1 hour**.
- Take a nightly logical dump as a second line of defence:
  `pg_dump -Fc sportconnect > backups/sportconnect-$(date +%F).dump`
  retained for 30 days; store off-site.
- Test restores quarterly — an untested backup is not a backup.

### Media storage

- When `SPORTCONNECT_S3_BUCKET` is used, enable **bucket versioning** and
  cross-region replication (or equivalent) so deleted/overwritten objects
  are recoverable. Private media (verification documents) must remain in
  the private bucket/prefix served only via authorised views.

### Monitoring & alerting

- **Uptime checks**: external probe (e.g. UptimeRobot/Better Stack) against
  `/health/` or the login page every 60s; alert on 2 consecutive failures.
- **Error tracking**: configure Sentry (`sentry-sdk` with Django integration)
  in production settings; alert on new issues and spike in event rate.
- **Celery/Redis**: monitor queue depth and worker heartbeat; alert if
  `deliver_notifications_task` or payment webhook processing lags.
- **Payments**: alert on any `PaymentWebhookEvent` with `error` set or
  unprocessed `payment.paid` events older than 15 minutes.
- **Logs**: JSON logs should be shipped to a log aggregator; keep at least
  30 days retention.

### Disaster recovery runbook

1. Declare incident; freeze deploys.
2. Restore Postgres to last known-good PITR timestamp.
3. Re-run `python manage.py migrate` and `python manage.py collectstatic`.
4. Replay unprocessed `PaymentWebhookEvent` rows via
   `payments.tasks.process_payment_webhook_task`.
5. Verify: login, feed, a booking flow, and one PayFast sandbox ITN.
6. Post-incident: document root cause and update this file.
