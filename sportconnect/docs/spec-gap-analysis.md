# Spec gap analysis — Connect.txt vs. implementation

Maps every top-level section of `Connect.txt` (product vision) to the Django
apps that own it and records status. Statuses:

- **Shipped** — implemented and covered by the component registry
  (`Naming conventions.txt` §13–25) and/or checkpoint tests.
- **Partial** — core capability exists; named sub-features remain.
- **Gap** — spec calls for it; not implemented.
- **Descope candidate** — spec itself defers it, or a deliberate product
  decision is needed.

## Foundational social features — Shipped

| Spec area | Owning apps |
|---|---|
| User profiles (athlete, professional, team/org) | `profiles`, `athletes`, `organizations`, `teams` |
| Content sharing, engagement, feed | `posts`, `discovery` |
| Social connections (follow/blocks/mutes) | `connections` |
| Notifications & activity | `notifications` |
| Search & discovery | `discovery`, `taxonomy` |
| Direct messaging (+ requests, groups, disappearing msgs, WS edit/delete/react/read receipts) | `messaging` |
| Content moderation & safety basics | `moderation` |

## Community-centered features — Shipped

| Spec area | Owning apps |
|---|---|
| Interest-based communities, announcements, resources, discussions, training plans | `communities` |
| Group challenges & competitions | `challenges` |
| Community events & meetups, local hub | `events`, `locations` |

## Athlete-specific features — Shipped

| Spec area | Owning apps |
|---|---|
| Performance tracking & analytics | `athletes`, `training`, `analytics` |
| Health & medical records (privacy-controlled, professional contribute access) | `health`, `privacy` (+ `core/fields.py` Fernet encrypted fields) |
| Achievement showcase | `gamification`, `profiles` |
| Athlete networking | `connections`, `discovery` |

## Professional & business features — Shipped

| Spec area | Owning apps |
|---|---|
| Coach/trainer tools, client management | `coaching`, `bookings` |
| Physio/sports medicine, nutrition professionals | `health`, `coaching`, `taxonomy` (professional types) |
| Team & organization management, recruitment tools | `teams`, `organizations`, `recruitment` |
| Content & education hub | `education`, `posts`, `videos` |
| Fan engagement | `events`, `posts`, `notifications` |

## Events, livestreaming, video — Shipped

| Spec area | Owning apps |
|---|---|
| Event discovery/management, registrations, results, certificates, volunteers, carpools | `events` |
| Virtual events & challenges | `events`, `challenges`, `videos` |
| Live broadcasting (LiveKit/Mux providers) | `videos` (`LiveStream`, provider fields, webhook endpoints) |
| Video library & playlists | `videos` |

## Endorsements, jobs, music, location — Shipped

| Spec area | Owning apps |
|---|---|
| Skill endorsements, reviews & testimonials | `reputation` |
| Job board, applications, alerts, recruitment posts, matching, gigs | `jobs`, `recruitment` |
| Music integration (Spotify), community music, privacy options | `music` |
| Google Maps integration, interest tagging, discovery tools | `locations`, `taxonomy`, `discovery` |

## Platform experience — Shipped / Partial

| Spec area | Status | Notes |
|---|---|---|
| Gamification & rewards | Shipped | `gamification` (badges, points, streaks, leaderboards) |
| Analytics & insights | Shipped | `analytics` + professional dashboards |
| Creator/business tools, professional dashboard | Shipped | `shop`, `bookings`, `payments`, `marketing` |
| Premium membership tiers / tip jar / donations | **Deferred (decided)** | Spec marks "Monetization Options (Future Phase)". Billing plumbing shipped in Phase 1: `PaymentMethod` tokenized methods, `Subscription.auto_renew`/`next_charge_at` + hourly `charge_due_subscriptions` task behind `SPORTCONNECT_SUBSCRIPTION_AUTO_RENEW`, dunning (3 retries → `past_due` → expire), manual-EFT `Payout` ledger + `PayoutDetail` capture + staff approval screen, SA VAT on `create_invoice`, PayFast/Ozow ITN amount reconciliation. Premium tiers themselves remain deferred; real payout disbursement rail is a Phase 3 item. |
| Marketing & growth (AdSense, SEO, social sharing) | Shipped | `marketing`, `_adsense_slot.html`, `seo_tags`/`core_tags` |

## Safety, security, privacy — Shipped

| Spec area | Owning apps |
|---|---|
| User verification | `verification` |
| Privacy controls (POPIA/GDPR-grade) | `privacy` — settings, consents, legal docs, export/delete requests, audit log |
| Content moderation | `moderation` (+ `SPORTCONNECT_MODERATION_AI_*` hook) |
| Platform security | `accounts` (2FA, sessions), `api` (keys, usage logs, webhooks) |

## Technical features — Mixed

| Spec area | Status | Notes |
|---|---|---|
| Responsive web app | Shipped | `sc-` design system, dashboard layouts |
| PWA / connectivity optimization | **Partial** | `manifest.webmanifest` + `sw.js` exist; offline mode, low-data mode, download-for-offline, data-usage controls not built (Phase 3 PWA offline item) |
| iOS / Android / desktop native apps | **Descoped (decided)** | No native codebase; formally descoped to PWA in the roadmap. |
| Developer API, webhooks, rate limiting, usage analytics | Shipped | `api` app (`ApiKey`, `WebhookEndpoint`, `ApiUsageLog`) |
| Cloud backup, data export (JSON/CSV), account portability, scheduled cleanup | Shipped | `privacy` export/delete requests + `SPORTCONNECT_SOFT_DELETE_RETENTION_DAYS` cleanup |

## Accessibility & inclusivity — Partial

- Present: semantic HTML, `aria-*`/`alt` coverage across ~71 templates, keyboard-operable `<details>` disclosures in shared partials, video caption tracks (`VideoCaption` + `<track>` rendering, owner upload UI).
- Missing/verify: high-contrast mode, adjustable text size, voice navigation, sign-language content, color-blindness palette check, age-appropriate filtering.

## Decisions (resolved)

1. **E2EE for direct messages — Descoped.** Server-side moderation
   (`moderation.auto_moderate_text` runs on every `send_message`) requires
   plaintext messages, so E2EE is incompatible with the shipped safety
   model. Encrypted-at-rest fields (`core/fields.py`) + disappearing
   messages remain. Revisit only if moderation moves client-side.
2. **Native mobile/desktop apps — Descoped to PWA.** Formal decision;
   `manifest.webmanifest` + `sw.js` are the supported surface.
3. **Premium tiers / monetization — Deferred.** Billing plumbing (saved
   payment methods, auto-renew + dunning, payouts, VAT) shipped in Phase 1
   so enabling tiers later is a config/product decision, not an
   engineering project.
4. **Accessibility pack — Phase 3.** Captions shipped (see Phase 3
   additions); high-contrast + text-size remain cheap CSS wins.
5. **Offline/low-data mode — Phase 3.** PWA groundwork exists; full
   offline is a separate epic.

## Phase 1 additions (post-analysis)

- **Feed unification** — `/api/v1/feed/` now consumes the same
  `build_algorithm_feed` buckets as the web feed via
  `discovery/scoring.py`; impressions recorded for all item kinds.
- **Health contribute access** — `HealthDataShare.access_level=contribute`
  lets a recipient (e.g. physio) add `PhysioSessionNote`s to the owner's
  record; audited (`health.shared_note_added`) and owner notified.
- **Messaging WS parity** — consumer now handles `message.edit`,
  `message.delete`, `message.react`, `message.read`; signals broadcast
  edits, deletions, reactions and attachment updates; read receipts push
  `read` events. HTTP endpoints remain the fallback for file uploads.
- **Payments completion** — see premium-tier row above.

## Phase 3 additions (post-analysis)

- **Media pipeline** — presigned S3 direct upload
  (`media:create_presigned_upload`/`confirm_presigned_upload`, endpoints
  `/media/presign/` + `/media/presign/<id>/confirm/`, gated on
  `AWS_STORAGE_BUCKET_NAME`); CDN URL layer (`media.storage.CDNS3Storage`
  via `SPORTCONNECT_CDN_BASE_URL`); video captions (`VideoCaption` upload/
  delete/set-default, `<track>` elements in the player); recording→replay
  promotion (`LiveStream.recording_url` + `promote_recording_to_replay`,
  LiveKit `egress_ended` and Mux `video.asset.ready` webhooks); Mux
  webhook svix-style HMAC verification (already shipped, now tested).
- **Fixed latent bug** — `MediaAssetListView` referenced a non-existent
  `MediaAsset.Status`; status tabs now filter on the latest
  `MediaProcessingJob` status annotation.
- **Wearables/geo** — provider retry backoff middleware, Strava webhook
  subscription management UI, `core/geo.py` bounding-box prefilter for
  `MapExplorerView`; PostGIS/TimescaleDB/pgvector decisions documented in
  `docs/telemetry-scale-decisions.md` (all deferred with triggers).
- **Feed ranking v2** — `discovery/scoring.py` impression dedupe
  (14-day `ContentImpression` window), author-diversity re-rank, and a
  seen-not-engaged score penalty; `docs/feed-ranking-decisions.md`.
- **API v2 (JWT)** — `/api/v2/` DRF endpoints (token obtain/refresh,
  me, posts, feed, notifications) via simplejwt; webhook delivery DLQ
  verified (exponential backoff + FAILED state already shipped).
- **Accessibility** — high-contrast + dark-theme toggles (pre-existing),
  adjustable text size (`data-fontsize`), video captions; audit +
  remaining manual items in `docs/accessibility-audit.md`.
- **Moderation SLA** — `Report.sla_deadline`/`sla_breached` (24h
  high-severity, 72h standard); queue triages oldest-first with breach
  badges.
- **FCM push** — `send_fcm_push` HTTP v1 provider now test-covered;
  service-account JWT minting path env-gated.

## Verification status

All spec areas marked "Shipped" correspond to apps with models, views,
templates, URL namespaces and (where applicable) checkpoint/flow tests in
`sportconnect/tests/`. This document should be re-run whenever Connect.txt
or the registry changes — it is the launch-readiness checklist.
