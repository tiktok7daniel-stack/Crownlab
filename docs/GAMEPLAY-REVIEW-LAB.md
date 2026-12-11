# Gameplay review lab — isolated implementation

Branch codex/gameplay-review-lab starts at UI commit 8494d7ffdd74561a6899fa3114bcc2c28522ba1d. Core was separately inspected at 2ae54446b5503e8ee9951ef1c3a994856a13f527; policy_preview.py was identical before the change. This is not a merged build or a release. No proprietary reference source, binaries, model weights, activation data, emulator input path or remote service changes.

## What runs

- Live → Open offline review works in browser preview and the desktop page. The lab accepts local JSONL recordings (maximum 5 MB, fewer than 10,000 decision rows), no upload. Imported outcomes, card choices and optional model scores are shown with their provenance. Missing scores remain unavailable.
- The independent manual practice arena permits card selection, drag/drop, cancellation, placement and reset. The arena is a simulated tile grid, not a game client. Manual reactions are recorded in the lab only; eight slot weights display normalized relative shares. No automatic reaction scheduling or game input.
- Farmer policy replay now emits a crownlab.policy-review/1 object with normalized card scores and play score for the recorded hand; the original decision remains unchanged. This is a conditional model preference, not win probability or proof of affordability/legality. Extreme and non-finite scores tested with synthetic model outputs.

## Obtain actual recorded model scores

Use a legitimately obtained compatible local Farmer ONNX checkpoint and an existing first-person Farmer self-play JSON record. Run in the isolated review environment (with the approved Python dependencies):

```powershell
python source/src/royale/policy_preview.py --checkpoint C:/QA/model.onnx --record C:/QA/replay.json > C:/QA/decisions.jsonl
```

PowerShell 7 or a UTF-8 output shell is required (Windows PowerShell 5.1 redirects to UTF-16 by default; convert to UTF-8 before loading). The replay runner's output declares control_disabled. Import decisions.jsonl via the lab. No checkpoint is bundled or substituted. Previously recorded model_worker events without scores still show recorded outcomes. Imported data is user-supplied, not independently authenticated by the page.

## Acceptance and limitations

Run the new unit tests, locked frontend build and offline browser checks via the branch-specific workflow. The new lab changes the Live layout; visual baseline and native Qt accessibility need review. The previous installer remains unchanged. LarryZero weights and authorized compatible runtime were not available; file presence in the reference payload is not proof of working integration. No live match, emulator or actual device control was tested or enabled. Native gameplay, full model parity, real card placement and in-game emote automation are not delivered by this lab. Do not treat this branch as a production update.

Integration owners must review diffs, legal provenance, exact integrated source, actual model load and authorized sandbox acceptance before considering inclusion. No merge, installer or release publication performed.

## First Windows CI observation

Run 48750126326 / job 149863498973, exact executable commit f30661bcdd078c97ed66c0972cd5be7535054087. At inspection: scoped checkout, Node/Python setup, offline arithmetic (4 test cases), offline state/parser (7 test cases), and locked npm install succeeded. Full frontend build and browser tests still in progress at this observation; do not infer their result. No real ONNX model or live game was exercised.
