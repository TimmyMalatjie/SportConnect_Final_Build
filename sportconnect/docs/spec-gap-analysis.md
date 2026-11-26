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
| Direct messaging (+ requests, groups, disappearing msgs) | `messaging` |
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
| Health & medical records (privacy-controlled) | `health`, `privacy` (+ `core/fields.py` Fernet encrypted fields) |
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
| Premium membership tiers / tip jar / donations | **Descope candidate** | Spec marks "Monetization Options (Future Phase)" |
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
| PWA / connectivity optimization | **Partial** | `manifest.webmanifest` + `sw.js` exist; offline mode, low-data mode, download-for-offline, data-usage controls not built |
| iOS / Android / desktop native apps | **Descope candidate** | No native codebase; PWA is the realistic answer. Needs explicit product sign-off. |
| Developer API, webhooks, rate limiting, usage analytics | Shipped | `api` app (`ApiKey`, `WebhookEndpoint`, `ApiUsageLog`) |
| Cloud backup, data export (JSON/CSV), account portability, scheduled cleanup | Shipped | `privacy` export/delete requests + `SPORTCONNECT_SOFT_DELETE_RETENTION_DAYS` cleanup |

## Accessibility & inclusivity — Partial

- Present: semantic HTML, `aria-*`/`alt` coverage across ~71 templates, keyboard-operable `<details>` disclosures in shared partials.
- Missing/verify: high-contrast mode, adjustable text size, captions/subtitles on videos, voice navigation, sign-language content, color-blindness palette check, age-appropriate filtering.

## Known gaps requiring decisions

1. **E2EE for direct messages** — spec's privacy emphasis suggests it; code has
   `SPORTCONNECT_FERNET_KEY` + `core/fields.py` encrypted fields and
   disappearing messages, but no E2EE DM layer. Recommend: document as
   post-launch hardening, not launch-blocking.
2. **Native mobile/desktop apps** — recommend formal descope to PWA.
3. **Premium tiers / monetization** — spec defers to "Future Phase"; confirm
   descope so it doesn't block launch.
4. **Accessibility pack** — decide which subset is launch-required
   (high-contrast + text-size are cheap CSS wins; captions need video pipeline work).
5. **Offline/low-data mode** — PWA groundwork exists; full offline is a
   separate epic. Recommend deferring beyond launch.

## Verification status

All spec areas marked "Shipped" correspond to apps with models, views,
templates, URL namespaces and (where applicable) checkpoint/flow tests in
`sportconnect/tests/`. This document should be re-run whenever Connect.txt
or the registry changes — it is the launch-readiness checklist.
