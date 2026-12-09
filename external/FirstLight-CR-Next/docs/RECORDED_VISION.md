# KataCR recorded vision evaluation

Use the separate KataCR environment documented upstream (Python 3.11, Linux, matching CUDA and dependencies). The FirstLight runtime remains Python 3.12. The exporter is intentionally a file-only research tool, not a game controller.

## Setup

Clone https://github.com/wty-yy/KataCR.git into a separate directory and check out revision `36ceb9fcfbd117c2ce3d97eacee435c1898eb7b8`. Install its documented dependencies in its own environment. Obtain the two detector checkpoints and card-classifier resources from the original project after verifying their provenance. The source expects `runs/detector1_v0.7.13.pt`, `runs/detector2_v0.7.13.pt`, and `logs/CardClassification-checkpoints`. Neither the resources nor the KataCR source have been imported here.

From the FirstLight-CR-Next root, while using the KataCR Python environment:

```sh
python -m integration.export_recorded_video --kata-root /path/to/KataCR --video /path/to/recording.mp4 --output reports/vision-run-001 --stride 3 --max-frames 300
```

The command writes JSON Lines containing observable estimates and structural checks, plus a summary with video SHA-256, source revision and processing latency. The output directory must not exist. A missing summary indicates an incomplete export. Frame times are nominal from frame index and reported FPS, not precise variable-frame-rate timestamps. The export excludes raw image crops and does not infer exact health, hidden cards or native state. Structural validity is not detection accuracy or policy readiness.

## Acceptance criteria

Use representative labeled recordings with a resolution supported by upstream. Compare class identities, side labels, card classification, board positions and elixir estimates against independently annotated frames. Report errors per class and distinguish missing detections from correct empty states. Current card coverage and Windows compatibility are not established. The exporter has not yet been executed against real video or model weights. No live screen capture, input automation or online game connection is included.
