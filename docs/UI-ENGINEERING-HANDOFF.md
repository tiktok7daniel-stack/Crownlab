# Crownlab 8.1.0 — UI engineering handoff (review candidate, not release)

## Scope and baseline

- Baseline: `865b34d340de5b1e2cb3b7c1f1d6d5542e8dd0bb`, verified as the head of `codex/github-update-bootstrap` at branch creation.
- Working branch: `codex/ui-completion`. No merges, force pushes, release or workflow changes.
- UI implementation only. The other agent retains Backend, ADB/MuMu, Supervisor, build, installer and updates. App.tsx changes are confined to compact/navigation state; the updater implementation is untouched.
- Reference: `RoyaleMind-UI-Atlas-AR.pdf`, 91 pages. Extracted text across all pages and inspected rendered contact sheets covering all 91; inspected key Setup and deck screenshots at larger resolution. No separate current-message image attachments available; no pixel-perfect comparison claimed.
- Reference map: deck editing pp. 2–13, 19–24, 31–32, 33–67, 74–84; Setup pp. 15–18, 25–27, 69–72, 85–88; Play pp. 29–30, 90–91; history pp. 14, 28, 68, 89. Compact has no dedicated screen documented in the atlas; keep existing Crownlab identity and real status.
- Reference calibration is 1080×1920 / 270 DPI (p. 26). Crownlab currently expects 720×1280 / 240 DPI. Do not change runtime requirements just to match screenshots; backend owner must verify calibration before a change.

## Implemented frontend changes

| Area | Work | Evidence status |
|---|---|---|
| Setup | Display comparison reports match/difference/unknown; preserves validated requirements; disabled desktop-only actions without Qt or during a live session; positive safe integer input; failure results handled; responsive table and step layout, compact rounded reference controls, keyboard focus and status | Code committed; UI and real device verification pending |
| Play | Confirmed deck scoped to device/account, unavailable actions and modes clearly labeled, guarded pending Start and errors, preserve chosen deck identity when editing | Code committed; runtime verification pending |
| Deck editor | Explicit Evo/Hero/Normal labels and selected slot hint, immutable personal draft snapshot, discard restores original names/forms/order, cancel drag does not mutate, lock edits during save, report activation failure separately | Code committed; pure draft/slot logic tested; rendered workflow pending |
| Compact | Guard duplicate window requests; only return to Play after successful geometry switch; keyboard tabs with accessible panel, long text wrapping, unavailable desktop status | Code committed; browser and native geometry verification pending |
| Other pages | Source paths for dashboard, live, cards, models, firstlight, crforge, records, matches, device and settings inventoried; retain existing navigation and functions | Source inventory only, full page-by-page visual audit outstanding |

## Backend contracts / coordination items

| Contract | UI uses | Backend acceptance or coordination request |
|---|---|---|
| setup_check(account, optional preview) | steps, devices, chosen, checked_at, manager, manager_version, discovery_error, preview | Confirm actual selected identity, port changes, stale state, Android 12/15, supported root and readiness. Expose authoritative requirements/match results rather than hard-coding new values in UI. |
| setup_locate_mumu, setup_download_mumu, setup_auto_mumu, setup_open_mumu, setup_android_help, select_emulator | existing actions only | Return explicit ok/error/cancelled/step/message; distinguish guided/manual vs completed automatic actions. Confirm supported install/create and root controls; do not report unsupported actions as successful. |
| setup_apply_display(width,height,dpi) | explicit confirmation, validated positive integers, recheck after action | Validate ranges, same-device identity, readback, rollback and whether restart is required; coordinate authoritative calibration values. |
| deck_save(name,cards,activate), use_deck(id), deck_check(cards), builder_cards, deck_pictures | existing card metadata and save/activation contracts | deck_save must return persisted id; use_deck returns deck_set/note; preserve ordered variants and verify exact form metadata. Distinguish saved but incompatible deck from activation success; evaluate whether library requires separate named duplicates, since save_custom currently deduplicates identical ordered cards. |
| state, win_compact(enabled) | pushed app state and verified compact response | Validate geometry on native Qt window, long strings and restore after minimize/maximize; no opponent data invented. |
| start_play, stop, record_screen, open_game_deck | existing actions | Validate return/error semantics and live states in authorized test environment; no additional action endpoints introduced. |

## Verification

- Exact Git blob `5698e433334aacf3de32b962f68ffa5c73cda313` (deck-workspace.ts) and `2028c75b9394ef2fd3fdb37c2f8451c54d29bb39` (test file) reproduced locally and matched via git hash-object; Node 22.16.0 `--experimental-strip-types --test tests/deck-workspace.test.mjs`: 5 tests, 5 passed, 0 failed.
- New browser spec: `source/web/e2e/ui-completion.spec.ts`. Offline Setup actions, display table, compact keyboard navigation, screenshot capture and narrow layout. NOT RUN.
- Full checkout blocked in this runtime: git ls-remote failed DNS resolution for github.com. GitHub connector can read/write individual files but provides no full local checkout or CI dispatch for this branch. No full tsc, Vite, Playwright, actual screenshots, pixel regression or installed Windows tests are claimed. Existing manual build workflows were not changed or triggered.
- For joint review on an authenticated Windows/dev checkout:
  ```powershell
  git fetch origin
  git worktree add ../Crownlab-UI origin/codex/ui-completion
  cd ../Crownlab-UI/source/web
  npm ci
  npm run build
  node --experimental-strip-types --test tests/deck-workspace.test.mjs
  npx playwright install chromium
  node preview-smoke.mjs
  npx playwright test e2e/ui-completion.spec.ts
  ```
  Browser tests require the existing Python web bridge dependencies/data. The screenshots written by Playwright are actual offline browser renders, not native desktop screenshots or real MuMu evidence. Collect native screenshots and compare against atlas at 100% scaling in light and dark themes, at 1600×1000, 1440×900, 850×900 and 420×540 compact where applicable. Review all other pages as well.
- Merge gate: compile and browser suites green; review visual screenshots; run real authorized Windows/MuMu tests; compare current development head and resolve any overlapping App.tsx or UI changes jointly. Do not merge or publish before gate is satisfied.

Status: **PARTIAL / REVIEW ONLY**. No production readiness, full visual parity, native integration or complete all-page acceptance claim.
