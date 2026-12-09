# Model artifacts

[Model manifest](../reports/MODEL_MANIFEST.json) records SHA-256, byte sizes, class IDs, placement card IDs and the stored evaluation metadata. The YOLO11s checkpoint has 393 classes including team variants and UI entities. Its sidecar sets image size to 1024. The placement checkpoint uses a 7-channel, 32 × 18 grid, a card-conditioned FiLM network of width 96 and 59 supported cards. Its sidecar records 14,613 moves and reports median gap 4.47213595499958 and same-lane rate 0.6213500784929357. The metrics are stored values.

The original repository labels its software MIT. Training scripts reference Ultralytics YOLO11s, real and synthetic imagery, render assets and replay footage. Placement is described as imitation learning from player moves. Ultralytics describes AGPL-3.0 and commercial licensing for its models. The existing handoff and repository do not establish checkpoint-specific or source dataset permissions for republication. The hand templates are recorded game artwork. Keep historical artifacts intact in local recovery and verify the applicable terms before uploading the complete history.

[Upstream attribution](UPSTREAM_ATTRIBUTION.md) · [Ultralytics licensing](https://www.ultralytics.com/legal) · [Supercell Fan Content Policy](https://supercell.com/en/fan-content-policy/)
