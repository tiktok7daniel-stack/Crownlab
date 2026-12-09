# Phase 02 · Live perception diagnosis

VERIFIED · Work started from clean `7cdeca593c1918317c2a645fb865342481ecdf63` on `codex/live-perception-card-fix`. The previous recovery bundle verified successfully. The 193-test baseline passed in 19.19 s. The four model checksums match the migration manifest.

VERIFIED · `runs/live-phone-test/` has 74 annotated historical phone frames, 578 × 1280. Comparing the exact recognizer ROIs with the visible cards showed that the third slot contains Rocket throughout the reviewed evidence. The visual deck is Skeleton Army, The Log, Rocket, Valkyrie, Witch, Mega Knight, Hog Rider and Wizard. Those eight cards appeared in the hand or next-card preview. Upstream templates contain Valkyrie but the fixed native DECK filter excludes it. Six of these cards have no examples in the upstream asset. Witch is the only overlap with the tactical DECK.

VERIFIED · On frame 00001, the third-slot ROI contains Rocket and the highest native score is Musketeer at about 0.26. The recorded third-slot abstention reproduces using only the frame and the native hand classifier. On darker frames other unsupported cards produce scores above the original threshold for Giant, Cannon or Witch.

INFERRED · The dominant failure is the candidate set. Upsampling cannot add missing card labels. We measured trimming/scale separately and kept battle geometry independent of hand recognition. The Windows absolute pixel trim is a plausible secondary issue. Readiness and elixir errors were measured independently of template recognition.

INFERRED · In the standalone analysis path Brain uses time differences and the default match state is absent. New read-only processing uses one elapsed monotonic timebase per stream. The original replay and its synthetic played-state behavior are the historical comparison path. A change in the absolute clock origin alone does not explain the missing deck labels.

REPORTED · The prior 90-second test reported zero logged proposals at reduced logging frequency. The exact count of internal decisions from that run is unavailable.
