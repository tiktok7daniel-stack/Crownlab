# Crownlab 8.1.0 — UI engineering handoff (review candidate, not release)

## Scope and baseline

- Baseline: `865b34d340de5b1e2cb3b7c1f1d6d5542e8dd0bb`, verified as the head of `codex/github-update-bootstrap` at branch creation.
- Working branch: `codex/ui-completion`. No merges, force pushes or releases. Phase II adds one isolated UI-only CI workflow; existing workflows remain unchanged.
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


## Phase II — independent QA corrections and additional UI review

Starting point: 4ce7727671559b1c90139b37827c114351298438. Agent 03 reports read at independent-qa head 9604aaf99b75f8781bb4968b9bb21575b0b05825: QA-BUG-REGISTER.md, QA-TEST-EVIDENCE.md, QA-INTEGRATION-HANDOFF.md.

| Finding | Implemented correction | Verification / disposition |
|---|---|---|
| QA-001 | Client handshake deadline 10 s; ordinary requests 30 s; named long-running setup/scan/update/job-start operations 300 s. Timers and map entries removed on result, deadline or synchronous dispatch failure. HTTP requests bounded and aborted on timeout. Late/duplicate replies ignored; failed handshake permits a fresh attempt. No automatic mutation retry. | PASS in isolated exact-source tests; real Qt/Windows closure pending Agent 03 retest. |
| QA-002 | Safely parse response envelopes, reject malformed JSON/null/arrays/missing data/invalid error, handle HTTP errors, isolate malformed push callbacks. | PASS in isolated exact-source tests; actual Qt retest pending. |
| QA-007 | Shared per-section JobPolling store, one client-side poll in flight across remounts, generation/job ID/sequence validation, monotonic event cursor, deduplicated capped logs, terminal state protection, duplicate start guard, scoped errors. Hook subscribes/unsubscribes; timer stops when unmounted. | PASS in six isolated tests; actual React/Qt lifecycle integration pending. |
| Additional stale state | Coalesced AppState refreshes, revision guard against later pushed state, timestamp comparison only when both values exist (current Python state has no t field). useCall results scoped to current method/arguments. Performance samples serialized. | Code reviewed against current Python contract; full UI testing pending. |

Timeout does not cancel a running native operation. Agent 01 must verify operation duration and cancellation/idempotency contracts, especially native file dialogs and automatic setup; do not retry an uncertain mutation without reading status. Client polling serialization cannot guarantee a server-side operation has stopped after its deadline. No Backend or release implementation changed.

### Additional frontend work

- Match history: atlas pp. 14, 28, 68, 89 reviewed again; compact heading/toolbar, accessible result/period filters, draw count and denominator, unknown outcome labeling, explicit refresh and pending/confirmed export.
- Device: account-scoped setup check, connection/status errors, disable selection when account missing/session active or browser-only, long paths wrap, correct misleading screen-only statement.
- Overview: responsive statistics and recent sessions, readiness respects backend can_start, Setup navigation.
- Live: loading state, native action error feedback, wrap long status and decisions.
- Settings: responsive preference rows, hotkeys and paths, error retry.
- Cards: filter reset, result count and responsive detail sheet, real clipboard confirmation.
- AI Models: verify returned selected model before navigation, pending and disabled controls, wrap model cards.
- Replay analysis / session history / evidence / performance: explicit loading and empty states, confirmed export/test-case path, filters, responsive navigation and tables, serialized samples.
- Shared Panel, Section, Seg and DataTable: min-width and wrapping, keyboard arrow/Home/End navigation (including RTL), scroll region focus, row Enter/Space and selected state, error announcements.
- Existing hidden/redirected FirstLight and CRForge pages are not re-enabled or redesigned; shared polling and common components cover their existing integrations. Atlas does not provide authoritative visual layouts for all Crownlab-specific laboratory pages; preserve Crownlab visual identity. Complete native visual matching remains open.
- No new production fake data or controls; synthetic data is confined to browser/unit tests.

### Executed exact-source evidence

Local environment: Linux, Node 22.16.0, TypeScript 5.8.3 (local compiler, not locked project compiler). Git blob SHA matches:
- bridge.ts: 7d788a2da93067796a012a572b2d520eff920b66
- job-polling.ts: b424848d5865990d1135bee9efd3b8e0133e2ff2
- tests/bridge.test.mjs: ecff3494086143f34e1be29c966c7c87a8c2b27f
- tests/job-polling.test.mjs: 1d8007354ae104b204ddb992453e4f63272b3d5e
- deck-workspace.ts: 5698e433334aacf3de32b962f68ffa5c73cda313
- tests/deck-workspace.test.mjs: 2028c75b9394ef2fd3fdb37c2f8451c54d29bb39
- Agent 03 original source/scripts/qa/bridge-regression.cjs: 399ca9ca31abf257bbb1ebba737d100cca7a4b2e (read from QA branch; not copied into product branch).

Commands executed against byte-matching local source:
```text
tsc --strict --noEmit --target ES2022 --module esnext src/lib/bridge.ts src/lib/job-polling.ts
Exit 0
node --experimental-strip-types --test tests/*.test.mjs
17 tests / 17 PASS / 0 FAIL (6 bridge + 6 polling + 5 deck)
node source/scripts/qa/bridge-regression.cjs
PASS valid reply resolves
PASS malformed reply rejects without escaping signal callback
PASS missing reply has a bounded timeout
Exit 0
```
No real Qt/Windows/game/installer test is implied. Agent 03 should independently rerun against the pinned integrated candidate.

### Dedicated CI coordination with Agent 01

New standalone `.github/workflows/crownlab-ui-review.yml` on UI branch only. It has read-only contents permission, exact branch filter and job guard. It does not alter existing build/release workflows, installer, updater, signing, production configuration or main. It builds from pinned source with sparse authenticated checkout (no legacy submodules/LFS smudge), locked npm dependencies, tsc, React build, regression tests, Chromium smoke, responsive and accessibility checks. It builds the previous Phase I commit separately to generate visual comparison baselines, compares actual candidate screenshots against that prior implementation, and retains browser renders/diffs and reports. The PDF atlas is a manual design reference, not the automated pixel baseline; intended visual changes still require explicit review. Artifact retention is one day; quota restrictions can block download. Browser fixture results do not prove native Windows/Qt/MuMu behavior.

Initial run 48548976571 (87d3d8448b48068327f42c06e5eec6171f8920ea) confirmed exact checkout and npm ci succeeded but tsc failed TS1005 at Cards line 40. Fixed missing JSX closing brace in 2e3be5922042fde4d40726b1b6d2e52038ed430f. Subsequent workflow refinements keep independent tests running after unrelated failures and preserve distinct screenshots/reports. Latest pre-handoff candidate 6c25eb8718bb23b81351baaa6f383a3074e299a4, run 48549544453 pending at inspection; no full compilation/build/visual/browser PASS claimed until exact run evidence is available.

Agent 01: review branch-only CI contract and keep it separate from production workflows. Do not copy UI branch into main or produce release until exact candidate compile/functional tests, visual review and actual Windows/Qt/MuMu acceptance pass. Agent 03: rerun original regressions plus new tests, review stale request semantics and report closure independently. Native screenshots against atlas still required. No direct conversation channel to either agent; this file is the shared coordination mechanism.

**Phase II status: PARTIAL / QA FIXES LOCALLY VERIFIED / INTEGRATION REVIEW REQUIRED.**


### Phase II follow-up — independent confirmation, QA-014 and Windows CI evidence

Agent 03 independent-qa head `4fa2de1f90ca556183a268026ca325ef10f8557b` records independent isolated PASS results for QA-001, QA-002 and QA-007; see its QA-BUG-REGISTER.md and QA-TEST-EVIDENCE.md. This confirms those regression fixes at the isolated source level, not native Qt integration. QA-014 was newly identified in that review and is also addressed:

- `c62bf130c7c10a3d1731144031fb2499ddf0c6e3`: validate persisted active deck/draft data, slot IDs, variants, nested original and legacy defaults; do not overwrite or delete malformed local storage merely by reading it.
- `140781805faeb9389d64acde29e2283667317e59`: five new storage regression tests.
- Exact source local rerun: **22/22 PASS** (6 bridge, 6 polling, 5 deck workspace, 5 storage); Agent 03 original deck-storage-regression.mjs independently authored suite rerun by Agent 02: **5/5 PASS**. Agent 03's own retest of QA-014 remains requested.
- Updated exact deck-workspace.ts blob: `2e8e0c4ce6e7e381dc2729c3480d34e9e77ae22e`; new storage test blob: `348b06c6eeea7338db5409e2abb55f932ab6b96e`.

Windows GitHub Actions run **48549874423**, exact commit `4f8878491502fad5ea75ae52fffd47671611e5c7`, job 149163768344:
- Locked dependencies, TypeScript compilation, production React build, 17 regression tests, Chromium installation, browser smoke: PASS.
- Responsive/acceptance: 14/15 PASS. One ambiguous Playwright name selector matched both Load MuMu and Download MuMu; exact selector corrected in `a0718503bcd83d1c854a50158933fb28403fbc16`, pending completed rerun.
- Pinned Phase I screenshot generation: 21/21 PASS. Candidate screenshot comparisons: 18/21 PASS; three visual differences at 850 px (play, decks, matches) remain unapproved. No snapshots overwritten or tolerance weakened.
- Full browser screenshots/diffs were generated by the runner, but GitHub artifact upload failed because repository/account artifact storage quota was exceeded. Do not claim full PNG retrieval or manual candidate/atlas visual approval.
- A bounded synthetic-fixture thumbnail diagnostic was added for visual review if artifact retention fails. It has not yet been verified in a completed run.

Latest executable/CI candidate: `e39905d31c16f9ea3aed1693becaa7f2935ab655`, run **48551140910**, pending at inspection. Documentation-only commits do not retrigger/cancel this candidate's run. Review the exact run before attributing results to this candidate. No direct agent messaging tool; shared handoff is the coordination channel. Agent 01 core branch had advanced to `8a1b8dd12059366bb6cee11f7784c1ca1851c13f` at inspection; no merge performed.

Agent 01: retain the isolated UI CI workflow and coordinate a native Windows/Qt/MuMu acceptance environment and artifact storage with the project owner. Agent 03: retest QA-014, examine latest CI, review the three visual differences against reference and validate integrated candidate. **Merge/release gate remains closed** until completed candidate functional checks, visual approval, real native integration and independent sign-off. No production config/installer/backend/updater change in this phase.

## Phase III — UI review and integration gate

Starting UI commit: `646d24414f63f50d946c96b4e55020dc29b77272`. Inspected Core `d8b51c61a28e6f58e5f072f030ce88c5c36819f3` and independent QA `4fa2de1f90ca556183a268026ca325ef10f8557b`. Detailed page, interaction, visual and asset findings: [UI-PHASE3-REVIEW.md](UI-PHASE3-REVIEW.md).

- Play/Decks medium-width panels restored to 20px inset; Matches export note spacing compacted. Previous visual differences were examined using actual runner thumbnails. Preserve responsive deck rows, real Draws/Refresh filters and honest disabled desktop actions; no snapshot approval, tolerance change or replacement of pinned baseline.
- Added explicit mutation, activation and clipboard acknowledgment handling; duplicate request guards; import/delete/save failure handling; browser-only mutation restrictions; native active deck selection and theme/language failure feedback. Current backend signatures reviewed without modifying them. Native runtime and persisted-data verification remain separate gates.
- Added four acknowledgment unit cases and 13 browser cases (dark routes at 1440/850/480, local preference reload/reset, browser mutation restriction); retained existing visual checks.
- First Phase III run 48553836379: 26/26 unit cases passed, TypeScript reported TS1005 Cards line 133; fixed in `6de2b6497b9aed34b2f26c4b0b54298c9f99d202`. Corrected exact candidate [run 48554108607](https://github.com/tiktok7daniel-stack/Crownlab/actions/runs/48554108607): locked dependencies, TypeScript, React production build, unit regression step, Chromium, browser smoke and responsive/acceptance steps all completed successfully. Visual result verified in final execution evidence below.
- No new third-party images, fonts or icon assets. Existing Inter/Lucide notices and card-art provenance reviewed; fan-content use/redistribution rights and actual asset integrity must be verified before distribution. See detailed review for missing forms/pictures and screenshot-derived asset.

Agent 01: coordinate native Windows/Qt/MuMu acceptance, actual data persistence and operation acknowledgment, asset/license packaging, remaining core gates. Agent 03: independently retest QA-014 and Phase III mutation acknowledgments, validate visual differences against reference and native screenshots. No direct agent communication or sign-off claimed. Do not merge or publish. **Status: functional and visual browser candidate verified; native integration gate remains open.**

## Final Phase III execution evidence — 2026-12-10

Exact executable source commit `6de2b6497b9aed34b2f26c4b0b54298c9f99d202`, Windows Actions [run 48554108607](https://github.com/tiktok7daniel-stack/Crownlab/actions/runs/48554108607), job 149178577218. Locked npm dependencies, TypeScript, React production build, Chromium and browser smoke all PASS. Unit regressions **26/26 PASS**, browser acceptance/responsive **28/28 PASS** (44.6s, including light/dark 1440/850/480, local preferences reload/reset, offline mutation guard), pinned reference generation **21/21 PASS**, candidate visual comparison **21/21 PASS** (24.1s). Play, Decks and Matches at 850px all pass. Baseline remains `4ce7727671559b1c90139b37827c114351298438`, tolerance unchanged; no approved candidate snapshot replacement. All test steps passed; overall run failure is the artifact retention step only: GitHub reported Artifact storage quota has been hit. Logs retained, compact fixture diagnostics step succeeded; full PNG archive not available from this run. Do not equate browser baseline success with exact atlas or native Qt visual approval.

Rechecked integration branch `e9d298bbad19c5cf6266575e3d66d794f898b599` and independent QA `e57d403c9f0db59f08f10add52df97a7872ab35e`; reviewed INTEGRATION-REVIEW-8.1.0.md and QA-PHASE3-ACCEPTANCE.md. Integration still pins prior UI `646d24414f63f50d946c96b4e55020dc29b77272`; Phase III QA protocol pins intermediate UI `40b8313ec23bb4c055c3664c2d47e1d157bd155d`. Request owner/Agent 03 review exact new executable source, rerun independent and integrated acceptance; unresolved dependency lock, QA-006/015, actual Qt/device and persistence gates remain. No merge, backend/installer/updater change, or release performed by Agent 02.

**UI automated acceptance: PASS. Artifact retention: FAILED (quota). Native and integrated acceptance/asset rights: OPEN. Production and main promotion: NOT APPROVED.**
