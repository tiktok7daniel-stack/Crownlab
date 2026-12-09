# Phase 02 · Operational validation

## Recorded phone evidence

VERIFIED · `Start-Clash-AI.ps1 -Source runs/live-phone-test -Output runs/phase02/phone-profile -SaveImages` processed all 74 screenshots with zero proposed decisions and zero actions. It executed Brain on all 74 battle-accepted images. There were 59 frames without a recognized native tactical card, 10 without a playable native card, and five with a playable card on which Brain returned None. The JSONL records the actual outcome and any explicit tactical wait rule instrumented in Brain. Its timestamps approximate the old logging cadence, since the PNGs lack capture PTS.

VERIFIED · Within those 74 offline frames, processing p50/p95 were 21.25/34.63 ms, and detector p50/p95 were 19.59/33.36 ms. These are replay observations. The native-profile diagnostic run on the same files also logged zero proposals, with its own defaults and confidence guard. It is separate from the historical 0.45 classifier benchmark.

VERIFIED · With manually supplied hand, readiness and integer elixir across the 23 reviewed frames, the same recorded detector outputs and native Brain produced zero proposals. Witch was playable on one of those frames. Unit detections and tactical correctness were not independently labelled on these images.

## Historical player-view replay and synthetic GPU

VERIFIED · An isolated run of `scripts/play_smart.py --dry recordings/player-view.mp4 --out runs/phase02/legacy-replay-isolated` reproduced six proposals at 13.6, 25.7, 31.7, 40.7, 60.3 and 61.5 s with the same card names. Some placement coordinates differed. A run alongside other GPU checks emitted five and skipped Minions; the replay's detector still uses its default wall-clock tracking when no timestamps are passed, a possible source of variation. The historical replay code and previously saved six images were preserved. The new read-only video input uses PTS when present.

VERIFIED · CUDA synthetic image on RTX 4060 Laptop GPU, YOLO 393 labels at size 1024. The observed library stages were 12.51 ms preprocessing, 9.81 ms inference and 0.41 ms postprocessing. These are single-image timings. Full suite passed **205 tests in 19.66 s**, with one existing docstring escape warning.

## Android and GUI

VERIFIED · ADB initially listed a USB NX789J. Subsequent checks had no authorized USB device. The PowerShell launcher validated scrcpy 4.1, the four model hashes and CUDA, and reported the missing USB device. Tk created the real device/deck/resolution controls and the missing-device status. Startup, disconnection, stale-frame handling and disabled control sockets have regression coverage with mocks.

BLOCKED · Fresh physical capture and live end-to-end timing require an authorized connected phone showing a manually started training match. No physical actions were executed. Existing captures in the cloud note remain REPORTED hardware context.

## Local evidence and recovery

VERIFIED · The 74 original PNGs were copied and SHA-256 verified under `C:\AI\Backups\Clash-AI-Next\phase02-evidence-20261203T155935Z\phone-frames`. Restore them to `runs/live-phone-test/` to rebuild the Phone profile. The protected folder includes `phone-frame-inventory.json` and both JSONL logs. Source frames, exact crops, annotations and contact sheets are local in `runs/phase02/phone-profile/`. Images and player identifiers stay outside Git and the knowledge exchange.
