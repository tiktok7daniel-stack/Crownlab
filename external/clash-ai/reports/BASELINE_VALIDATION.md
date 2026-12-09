# Baseline validation · 2026-12-03

## Current session

| Check | Status | Result |
|---|---|---|
| Upstream | VERIFIED | Local initial HEAD and public upstream HEAD both `093604e9a844d1032204f866bb76f9be8458bb87`. 185 reachable commits. At capture the index was unchanged and two tracked Python files had local edits. |
| Original suite | VERIFIED | 192 passed in 23.49 s with isolated pytest temporary directory. Default temporary-directory teardown initially returned Windows access denied. |
| Suite with 1 FPS regression | VERIFIED | 193 passed in 22.43 s. One existing Windows-path docstring escape warning surfaced via the new CLI regression test. |
| FIX-002 | VERIFIED | 548 retained hand templates and approximately 0.069 s import after dependencies were loaded. |
| Models | VERIFIED | YOLO inference on RTX 4060 Laptop GPU with CUDA available, 393 class IDs, image size 1024. Placement loaded 59 card IDs and returned a normalized 32 × 18 map. |
| Clean spectator replay | VERIFIED | 1080 × 2400, 7,177 frames, 55.67 FPS average, dry exit 0 and zero proposals. The battle gate accepted 30/718 frames with every-tenth-frame sampling. |
| Clean player replay | VERIFIED | 1080 × 2400, 3,675 frames, 53.70 FPS average, dry exit 0 and six annotated proposals. |
| Existing output | VERIFIED | 43 readable PNGs across diagnostic (13), second-test (24) and player-test (6). |
| Recovery backup | VERIFIED | 28,861 files and 5,821,828,105 bytes. Files hashed. Snapshot Git verification and separate clone from the Git bundle passed. |
| History secret scan | VERIFIED | Scanned 185 commits and 461 reachable blobs at capture, including archived JSON and checkpoint ZIP members. Four pattern hits resolved to numeric template image arrays. A pattern scan has finite coverage. |
| Private destination | VERIFIED | Correct owner, private, default branch `main`, starter README commit `8d050141935ba1833b7f45a018ec743e6d3b022a`. |
| Git authentication | VERIFIED | HTTPS lookup and fetch of the private starter commit succeeded through Git Credential Manager. |
| Tag and fresh GitHub clone | NOT RUN | Source history publication pending. |
| Internal MuMu capture and device actions | NOT RUN | Replay and synthetic checks require no device. |

Player proposals reproduced at 13.6 s Giant with learned placement, 25.7 s Musketeer against Giant, 31.7 s Knight against Giant, 40.7 s Minions against Giant, 60.3 s Mini P.E.K.K.A against Archers, and 61.5 s Fireball targeting three detected units. Dry-run proposals leave the recording unchanged.

## Earlier annotated replay

REPORTED · The input already had FirstLight overlays. The run generated 23 Fireball and one Cannon proposal. Five selected screenshots had preliminary elixir values close to their displayed integers. No real actions were executed. An independent clean-frame review is needed to attribute visual errors and assess accuracy.

See [performance](../docs/PERFORMANCE.md), [file inventory](FILE_INVENTORY.json), [model manifest](MODEL_MANIFEST.json), and [recovery](../docs/RECOVERY.md).
