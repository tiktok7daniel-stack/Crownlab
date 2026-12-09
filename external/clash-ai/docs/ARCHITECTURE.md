# Native architecture

INFERRED from the current source.

| Stage | Implementation |
|---|---|
| Inputs | PyAV decodes recorded video in `scripts/play_smart.py`. `clashai/device.py` implements a separate H.264 scrcpy acquisition and control interface via ADB. |
| Battle and resources | `clashai/battle.py` gates battle frames and estimates elixir and card readiness. `clashai/hand.py` compares grayscale crop features against compressed card templates for the configured deck. |
| Vision and tracking | `clashai/detect.py` selects native YOLO by default. `detect_yolo.py` crops the arena, falls back from the TensorRT engine to the checkpoint, and uses ByteTrack. `identity.py` and `motion.py` track team, name and motion; short dropouts can use a predicted position. |
| Tactics | `clashai/brain.py` chooses a proposal from detected units, hand, readiness, elixir and time. `clashai/placement.py` predicts a location for supported cards and masks tiles by placement constraints. |
| Replay | The dry path prints proposals and writes annotated PNGs. Its simulated decision state does not alter the recorded video. `scripts/replay_logs.py` separately re-evaluates logged decisions. |

See the [original handoff](../HANDOFF.md) for experiments and implementation history.
