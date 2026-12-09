# Known issues

- VERIFIED · Dry replay now uses presentation timestamps for detector and Brain timing when available. It still selects samples by frame index using average FPS and falls back to frame-index timing when PTS is missing.
- VERIFIED · The spectator recording has a different HUD. The current gate accepted 30 out of 718 frames when sampling every tenth frame. Evaluate a spectator-specific classifier with labeled evidence before changing the player-interface gate.
- INFERRED · The internal device client defaults to USB and passes scrcpy server version 4.1. REPORTED · Standalone scrcpy 5.0.1 recorded MuMu Android 12 at `127.0.0.1:16416`, model SM-S908N, with 1080 × 2400 recording and 1088 × 2400 texture. NOT RUN · Internal MuMu compatibility.
- INFERRED · Hand features are filtered to the configured deck. Generalization to unfamiliar decks and current card variants is unmeasured.
- NOT RUN · Controlled accuracy, sustained end-to-end live latency, live device actions and win rate.
- BLOCKED · The training scripts refer to external datasets, including `D:/clash-ai-dataset`, which was absent on the current host.
- VERIFIED · The Phone profile reached 93.3% on one development holdout. Grey Wizard, Valkyrie, Witch or Hog Rider artwork can yield an abstention when the score or margin is insufficient. Independent live accuracy and performance at higher physical capture resolutions remain unmeasured.
- INFERRED · The Phone profile recognizes the observed eight cards and supplies only Witch to the native tactical engine. Unit team and position accuracy, including native-deck assumptions in detector identity tracking, requires separately labelled footage.
- VERIFIED · The legacy detector previously used processing time and had varying decisions. The new dry-run timebase produced identical five proposals in two runs on the archived replay. See the [Phase 03 report](../reports/handoff/07-native-live-validation-ar.md) for coordinates and timing limits.
- VERIFIED · The live sample contains some phantom detections near towers and during tracker coasting. More diverse training matches are needed to measure unit precision, team errors and proposal quality.
