# Accessibility audit — Phase 3.5

Scope: keyboard navigation, visual adjustments, media accessibility.
Method: static review of `templates/base.html`, `static/core/css/base.css`,
shared includes, and per-app templates. Manual screen-reader and
real-device testing still recommended before release sign-off.

## Shipped / verified in code

| Area | Implementation |
|---|---|
| Skip link | `.sc-skip-link` → `#main-content`, visible on `:focus` (`base.html`, `base.css:143`) |
| Focus visible | Global `:focus-visible` outline using `--sc-primary` (`base.css:1566`) |
| Reduced motion | `prefers-reduced-motion` collapses animations/transitions site-wide (multiple breakpoints) |
| Dark theme | `data-theme="dark"` token overrides + navbar toggle (`sc-theme` localStorage) |
| High contrast | `data-contrast="high"` token overrides incl. dark-mode combo (`base.css:1739`) |
| Text size | `data-fontsize` = large/xlarge scales root font-size; navbar cycle toggle (`sc-fontsize`) |
| Keyboard: nav dropdowns | Escape closes menus, `aria-expanded` maintained (`_navbar.html`) |
| Keyboard: collapsibles | `.sc-collapse` toggles are `<button>`s with `aria-expanded` |
| Keyboard: command palette | `/` shortcut, Escape to close, arrow-key navigation (`command_palette.js`) |
| Captions | `VideoCaption` + `<track>` elements on both player variants (Phase 3.1) |
| Form labels | `_form_field.html`/`_form_fields.html` shared partials enforce `<label>` association |
| Live regions | `_messages.html` flash region; check `aria-live` usage per page when adding dynamic content |

## Known gaps / manual follow-ups

- **Modal focus trapping** — `_confirm_dialog.html` and palette overlay
  should trap Tab within the dialog and restore focus on close; verify
  per-dialog before sign-off.
- **Image alt text** — media picker/upload flows need alt-text prompts;
  audit `media/` templates for `<img>` without alt.
- **Color-only status** — `sc-status`/`sc-badge` pills rely partly on
  color; high-contrast mode mitigates, but icons/text labels preferred.
- **Touch targets** — bottom nav and table row actions should be ≥44px;
  audit on real devices.
- **Screen reader pass** — NVDA/VoiceOver walkthrough of feed, booking
  checkout, and report flow not yet performed.
- **`prefers-contrast` media query** — OS-level contrast preference is
  not yet mapped; users must use the in-app toggle.

## Test hooks

- `core/tests/` — template-level checks live near their apps; no dedicated
  a11y test suite yet. Consider `pytest-axe`/`django-axe` for CI if the
  team adopts it.
