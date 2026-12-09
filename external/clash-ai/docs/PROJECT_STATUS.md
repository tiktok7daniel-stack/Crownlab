# Project status · 2026-12-03

Clash-AI-Next is the active Windows evaluation project. The upstream base is `093604e9a844d1032204f866bb76f9be8458bb87`. FirstLight remains separate.

| Item | Status |
|---|---|
| Source, local patches, pretrained models and replay artifacts | VERIFIED · preserved in the protected snapshot |
| Existing private destination | VERIFIED · `tiktok7daniel-stack/Clash-AI-Next`, default branch `main` with an initial README commit |
| Offline validation | VERIFIED · 193 tests passed, GPU synthetic inference and placement succeeded |
| Replay | VERIFIED · six player-interface proposals and zero spectator proposals in this session |
| Git authentication | VERIFIED · Git Credential Manager fetched the existing private branch over HTTPS |
| History publication | BLOCKED · checkpoint and training artifact redistribution terms require resolution |
| GitHub fresh clone and `v0.1.0-baseline` | NOT RUN · publication prerequisite |
| Internal MuMu compatibility and live action integration | NOT RUN |

Phase 02 is available locally on `codex/live-perception-card-fix`. VERIFIED · Phone profile 83/89 reviewed visible slots and 92/92 readiness indicators on a development holdout from one match. Rocket in slot 3 was 23/23. The 74 saved frames produced zero proposals after supplying the native tactical gates. The GUI and 205 tests passed local checks. BLOCKED · A fresh live session needs a connected authorized phone and a manually started training match. [Phase 02 evidence](../reports/handoff/05-live-validation.md)

Phase 03 · VERIFIED · Repaired first-frame USB capture and observed 140 battle frames in one Training Camp opening with the Native profile. 102 frame-level proposals, zero actions, and 52/52 reviewed stable slots across four cards. 207 automated tests passed. BLOCKED · Further independent live matches after USB disconnection. [Phase 03 live report](../reports/handoff/07-native-live-validation-ar.md) · [Preferred-deck capability matrix](TACTICAL_COVERAGE.md)

Phase 04 · VERIFIED · CR-Bot v0.5 loaded and ran on CPU and CUDA. The separate Hog 2.6 base-form profile produced one distinct proposal across eight admitted opening frames from a reviewed replay. 216 automated tests passed. The native replay output matches Phase 03 exactly. BLOCKED · Independent full-match strategic and live validation require complete reviewed public telemetry and an authorized connected phone. [Phase 04 handoff](../reports/handoff/08-neural-deck-validation-ar.md)

See [validation](../reports/BASELINE_VALIDATION.md), [recovery](RECOVERY.md), and the [private destination](https://github.com/tiktok7daniel-stack/Clash-AI-Next).
