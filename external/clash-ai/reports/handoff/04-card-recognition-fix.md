# Phase 02 · Card recognition repair

VERIFIED · Implementation commit `ff199153661b5846871cd8e56e8b37c0384f2092`. The Phone profile uses the original grayscale similarity method with visually labelled local examples. The native template bank and the original `read_hand` entry point retain their defaults. Phone recognition scores the strongest example per distinct label, rejects scores below 0.62, rejects margins below 0.08 and abstains on duplicate labels. It reads readiness using the magenta cost badge. Only cards in the native `DECK` reach Brain's tactical gates. For the phone deck seen in the footage, only Witch overlaps.

| Measured outcome at 578 × 1280 | Legacy | Phone |
|---|---:|---:|
| Correct visible, stable cards | 5/89 | 83/89 (93.3%) |
| Slots 1 / 2 / 3 / 4 | 1/23, 4/20, 0/23, 0/23 | 19/23, 18/20, 23/23, 23/23 |
| Fully correct four-slot hands, including empty slots | 0/23 | 18/23 |
| Incorrect accepted labels | 47/92 | 0/92 |
| Visible slots with abstention | 37/89 | 6/89 |
| Frames with duplicate accepted labels | 8/23 | 0/23 |
| Correct readiness, including empty slots | 57/92 | 92/92 |
| Elixir within one displayed unit | 23/23 | 23/23 |

VERIFIED · Eleven calibration and 23 development-holdout files are disjoint, from the same match. The derived profile includes extra grey variants selected while diagnosing the development set. The acceptance target of 95% visible-card accuracy was missed. The six remaining stable misses are abstentions. In six annotated card-selection examples the raised card was rejected each time, with the other visible slots still recognized. Independent cross-match and cross-device validation remain pending.

VERIFIED · On the same stored frames upscaled to 1920 and 2688, proportional trimming kept 83/89 correct visible slots. A fixed five-pixel trim fell to 81/89 and 76/89 respectively. Physical intermediate and native captures were unavailable. At the original 1280 size both trims scored 83/89. The evidence supports scaling the inset while keeping the original ROI centers and battle gate.

VERIFIED · Mean absolute error against the displayed elixir integer was 0.439. That compares two screen readouts, with no fractional ground truth. The existing elixir reader was preserved.

VERIFIED · Original template bank SHA-256 `bd0fd7c1776f242f572f966af7429238d96c1aac3ca4c26bf228fbb918d40d` and all four model files match the pre-change values. No additional artwork is tracked. Reproduce the benchmark with `.venv-yolo\Scripts\python.exe scripts/benchmark_hand.py`. [Full metrics and sample checksums](../CARD_RECOGNITION_BENCHMARK.json)
