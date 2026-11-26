# SportConnect Public API (v1)

The v1 API is a plain-Django JSON layer — no DRF. Endpoints live under `/api/v1/`
and are implemented in `api/views.py`.

## Authentication

Two schemes are accepted (see `api.views._resolve_api_user`):

- **Session auth** — for first-party/browser clients; unrestricted scopes.
- **Bearer API key** — `Authorization: Bearer <key>`. Keys are created in the
  HTML UI at `/api/keys/`. Only the SHA-256 hash is stored. Keys carry
  `read`/`write`/`admin` scopes; `GET/HEAD/OPTIONS` require `read`, other
  methods require `write`.

Rate limits (fixed window, Redis-backed cache):

- Authenticated: 120 requests/minute per user or key.
- Public endpoints: 60 requests/minute per IP.

Every `/api/v1/` request writes an `ApiUsageLog` row (path, method, status,
`response_ms`, IP, parsed user-agent) via `api.middleware.ApiUsageMiddleware`.

## Public endpoints (no auth)

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/v1/health/` | Service health check |
| GET | `/api/v1/events/` | Upcoming published events |
| GET | `/api/v1/jobs/` | Active job listings |
| GET | `/api/v1/articles/` | Published articles |

## Authenticated endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/v1/me/` | Current user profile summary |
| GET/POST | `/api/v1/posts/` | List feed posts / create a post (`body`, `post_type`) |
| GET | `/api/v1/feed/` | Personalized recommendations |
| GET | `/api/v1/communities/` | Communities visible to the user |
| GET | `/api/v1/notifications/` | Recent notifications |
| POST | `/api/v1/notifications/mark-read/` | Mark all notifications read |
| GET | `/api/v1/profiles/<slug>/` | Public profile by slug |

POST `/api/v1/posts/` accepts a JSON body; `body` is required and is
sanitized server-side (HTML stripped) before storage.

## Webhooks (outbound)

Users can register `WebhookEndpoint`s at `/api/webhooks/`. Deliveries are
queued as `WebhookDelivery` rows and sent by
`api.services.process_pending_webhooks` (Celery beat every 5 minutes via
`api.tasks`). Payloads are signed with HMAC-SHA256 in the
`X-SportConnect-Signature` header using the endpoint secret; the event name
is in `X-SportConnect-Event`. Failed deliveries retry with exponential
backoff up to `max_attempts`.

Inbound provider webhooks:

- `POST /wearables/webhook/` — Strava subscription events (pydantic-validated
  in `wearables/schemas.py`).
- `POST /payments/payfast/itn/` — PayFast ITN (signature-verified, then
  pydantic-validated in `payments/schemas.py`).
