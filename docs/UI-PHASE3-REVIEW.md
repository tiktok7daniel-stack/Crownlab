# UI Phase III — page, interaction and asset review (OPEN)

Phase III baseline 646d24414f63f50d946c96b4e55020dc29b77272. Core inspected at d8b51c61a28e6f58e5f072f030ce88c5c36819f3; independent QA at 4fa2de1f90ca556183a268026ca325ef10f8557b. No merge or native runtime/production acceptance.

## Visual reference and decisions

Reopened RoyaleMind-UI-Atlas-AR.pdf, 91 pages, rendered all pages into six contact sheets; inspected pages 14, 29–32 individually. The atlas mainly covers Decks, Play, Setup/settings and history, in light mode. It is not a full design spec for Crownlab's laboratory routes, dark theme or 850px layout. Preserve original Crownlab identity, green action accents, violet Evo and amber Hero, use text as well as color, do not reproduce the reference product branding, proprietary services, licensing controls or screenshots as shipped assets.

Prior run 48551140910 at e39905d31c16f9ea3aed1693becaa7f2935ab655: locked build, 22 unit regressions, smoke and 15 responsive tests passed; visual 18/21. Extracted actual Phase I/II thumbnail pairs from job 149168323309 log, despite artifact upload quota failure. Play 850: 34,137 pixels (reported 0.05 ratio), Decks 850: 16,373 (0.03), Matches 850: 15,896 (0.03). Full PNG not obtained for that run. Differences reviewed:
- Play/Decks: Phase II shared Panel changed fixed p-5 to responsive clamp, producing a few pixels of inset and vertical shift. Phase III restores 20px inset for direct deck workspace panels at 768–1023px, retains smaller phone padding. Keep 4+4 cards at narrow width and 8 in a wide content area; this is intentional legibility, not reference pixel duplication.
- Matches: preserve new Draws filter, Refresh, disabled export and explanation for browser; tighter export explanation spacing. These controls are intentional and should not be removed to satisfy old image. Atlas pp14/28/68/89 show empty result, filters and setup CTA; no fake unsupported win-chance/medal filters.
- Decks: disabling browser-only import/save mutations is intentional; browser draft editing remains local. Exact backend read/activation confirmation required.
- Baseline pinned at 4ce7727671559b1c90139b37827c114351298438; maxDiffPixelRatio remains .02. No snapshots overwritten or candidate differences automatically approved. Keep any failures visible pending owner/QA review.

## Page inventory and coverage

| Route | Atlas coverage | Reviewed interaction surface / status |
|---|---|---|
| Play | pp29–30,90–91 | mode picker, deck receipt, copy/change/edit/confirm, compact navigation, unavailable state; real desktop/operation state pending |
| Decks | pp2–13,19–24,31–67,74–85 | library search/filter, preset, draft, slot variants, copy/save/use/import/favorite/delete; mutations hardened, real persistence pending |
| Matches | pp14,28,68,73,86,89 | tabs, filters, refresh, export, empty CTA; export requires path acknowledgment; real results pending |
| Setup | pp15–18,25–27,69–72,85–88 | eight checks, device setup, display/selection; real device/vendor support and calibration pending |
| Settings | pp15–18,69–72 | local theme/text/layout/motion/time/notice prefs, language, native window actions, version and diagnostics; new preference persistence tests |
| Device | Setup-related only | setup_check/device_scan, select/refresh; no device claimed connected |
| Cards | pp20,31–32,75–81 (catalog) | filter/search/reset/detail/copy ID; new acknowledgment check |
| Overview (dashboard) | no authoritative match | dashboard data, status/navigation; preserve own design |
| Live | no authoritative match | live read/status, unavailable controls; native pending |
| AI Models | partial best-deck catalog, no actual model-management spec | models/deck pictures, select/model library; native pending |
| Replay analysis (records/history) | partial history only | session records, replay/evidence/performance, filters, export and case creation; no full native dataset |
| Compact | no authoritative layout | tabs, return/full-window controls; 420px browser fixture; native geometry pending |
| FirstLight, CRForge | no authoritative match | historical routes redirect to models; source inventory; do not re-enable |
| knowledge, performance, replays | no authoritative match | historical addresses redirect to history; source inventory; no claim all hidden controls clicked |

All active routes included in existing light responsive tests; Phase III adds dark 1440/850/480 route checks, persistence on reload, and no desktop mutation calls in browser. Existing visual spec checks 10 routes at 1440/850 + compact. The old baseline is a previous Crownlab build, not the atlas itself. Full native/real backend click-through and all populated-data interaction states remain outstanding.

## Bridge API review (latest Core source)
Inspected source/src/qt_ui/web/api.py CALLS and bridge.py native actions/dispatch. The current backend rejects non-array request args before dispatch. Current deck_import, deck_delete, deck_favorite, deck_save return {ok:true} on success; deck_save includes id. use_deck returns model_set, deck_set, note (no generic ok). copy returns {ok:true}. start_play, stop, record_screen, open_game_deck return ok or error. set_theme returns ok; set_language returns state with language or error. history_export returns path/error. No new endpoints introduced. Name/signature/response review is not proof of actual storage durability or full Qt lifecycle; Agent 01/03 must verify native save acknowledgment and device actions. Existing QA-001/002/007 isolated independent PASS, QA-014 fixed by Phase II, independent retest still requested. QA-003/004 isolated Core PASS; QA-005 dependency lock gate and remaining Core findings tracked by Agent 03; do not close them from UI evidence.

Changes in Phase III: shared requireOk/requireDeckActivation/copyConfirmed; guard duplicate deck mutations/import, confirmation for delete, explicit missing ID/error, no preview mutations, native active deck not replaced by stale preview data, show clipboard/theme/language failures; keep local appearance prefs. For actual Qt timeout the operation may continue; never retry mutations automatically. No Backend, Installer or Updater implementation changed.

## Asset provenance and release gates
Read source/web/package-lock.json (lockfile v3, 570 package entries): @fontsource-variable/inter 5.3.1 OFL-1.1; lucide-react 1.89.0 ISC; radix-ui 1.8.4 MIT; shadcn 4.24.1 MIT; react 19.3.1 MIT; tailwindcss 4.3.5 MIT; motion 15.0.2 MIT. Official terms https://github.com/rsms/inter and https://lucide.dev/license (include applicable inherited MIT notices). Retain full upstream license/copyright notices in distribution, not just package metadata. No new binary image/font/icon assets introduced. CrownlabMark is existing project SVG, not RoyaleMind artwork.
Read LICENSES/assets-royale-NOTICE.md and source/assets/royale/display/manifest.json blob 3aaa92a26e86f34bfe7925f8e65d682dce1269d6: RoyaleAPI/cr-api-assets commit b4530a1043b213ee2baf9c50a3d0d7fae22c2313, 13 missing forms and 26 cards without picture. Fan Content Policy https://supercell.com/en/fan-content-policy/ is conditional, not a blanket grant of redistribution or commercial use. Existing screenshot-derived bowler_hero.jpg requires owner rights review. Project license notice is provenance, not proof of image clearance. Do not copy atlas art, other product branding or images to fill gaps. Existing assets must be independently hash-verified and owner-approved for intended distribution; package license notices and permission for actual use remain release gates. Browser fixtures use test-only SVG, not real card pictures.

## Execution evidence
Prior run 48551140910 had 15/15 responsive and 18/21 visual; phase III first run 48553836379 at 66c9e88ddc67ae6ed7e0a2ccd6af4e433c4f5f92 had 26/26 unit tests, TypeScript TS1005 Cards line 133 (missing separator), corrected in 6de2b6497b9aed34b2f26c4b0b54298c9f99d202. Corrected exact run evidence is recorded below. No native Windows/Qt/MuMu, no production release. Coordinate with Agent 01 and independent QA via shared handoff; no direct confirmation from them claimed.

## Final Phase III execution evidence — 2026-12-10

Exact executable source commit `6de2b6497b9aed34b2f26c4b0b54298c9f99d202`, Windows Actions [run 48554108607](https://github.com/tiktok7daniel-stack/Crownlab/actions/runs/48554108607), job 149178577218. Locked npm dependencies, TypeScript, React production build, Chromium and browser smoke all PASS. Unit regressions **26/26 PASS**, browser acceptance/responsive **28/28 PASS** (44.6s, including light/dark 1440/850/480, local preferences reload/reset, offline mutation guard), pinned reference generation **21/21 PASS**, candidate visual comparison **21/21 PASS** (24.1s). Play, Decks and Matches at 850px all pass. Baseline remains `4ce7727671559b1c90139b37827c114351298438`, tolerance unchanged; no approved candidate snapshot replacement. All test steps passed; overall run failure is the artifact retention step only: GitHub reported Artifact storage quota has been hit. Logs retained, compact fixture diagnostics step succeeded; full PNG archive not available from this run. Do not equate browser baseline success with exact atlas or native Qt visual approval.

Rechecked integration branch `e9d298bbad19c5cf6266575e3d66d794f898b599` and independent QA `e57d403c9f0db59f08f10add52df97a7872ab35e`; reviewed INTEGRATION-REVIEW-8.1.0.md and QA-PHASE3-ACCEPTANCE.md. Integration still pins prior UI `646d24414f63f50d946c96b4e55020dc29b77272`; Phase III QA protocol pins intermediate UI `40b8313ec23bb4c055c3664c2d47e1d157bd155d`. Request owner/Agent 03 review exact new executable source, rerun independent and integrated acceptance; unresolved dependency lock, QA-006/015, actual Qt/device and persistence gates remain. No merge, backend/installer/updater change, or release performed by Agent 02.

**UI automated acceptance: PASS. Artifact retention: FAILED (quota). Native and integrated acceptance/asset rights: OPEN. Production and main promotion: NOT APPROVED.**
