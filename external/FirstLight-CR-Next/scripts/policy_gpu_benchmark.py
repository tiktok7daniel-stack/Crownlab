import ast
import gc
import sys
import json
import math
import time
import hashlib
import statistics
import traceback
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[1]
upstream = root / "upstream" / "firstlight"

sys.path.insert(0, str(upstream))

import torch

from native_runner.training.v4.policy_session import (
    load_policy_v4
)

expected_revision = (
    "4c82496ad5af49a3c7ea2392f26ff7bac33d9707"
)

revision = subprocess.check_output(
    ["git", "-C", str(upstream), "rev-parse", "HEAD"],
    text=True
).strip()

if revision != expected_revision:
    raise RuntimeError("Unexpected FirstLight revision")

if not torch.cuda.is_available():
    raise RuntimeError("CUDA unavailable")

torch.set_num_threads(1)
torch.manual_seed(42)

print("=== FIRSTLIGHT POLICY BENCHMARK ===")
print("GPU:", torch.cuda.get_device_name(0))
print("PyTorch:", torch.__version__)
print("CUDA:", torch.version.cuda)

# Extract the original synthetic test fixture.
# Do not execute unrelated tests or require pytest.

fixture_path = (
    upstream / "native_runner" / "tests"
    / "test_training_v4_model.py"
)

tree = ast.parse(
    fixture_path.read_text(encoding="utf-8-sig")
)

nodes = []

for node in tree.body:
    if isinstance(node, ast.Import):
        if any(a.name == "pytest" for a in node.names):
            continue
        nodes.append(node)

    elif isinstance(node, ast.ImportFrom):
        if node.module == "pytest":
            continue
        nodes.append(node)

    elif isinstance(node, ast.FunctionDef):
        if node.name in {"_catalog", "_batch"}:
            nodes.append(node)

fixture_module = ast.Module(
    body=nodes,
    type_ignores=[]
)

namespace = {}

exec(
    compile(fixture_module, str(fixture_path), "exec"),
    namespace
)

fixture = namespace["_batch"]

checkpoint_root = upstream / "checkpoints"

manifest = json.loads(
    (checkpoint_root / "manifest.json").read_text(
        encoding="utf-8-sig"
    )
)

entries = manifest["models"]

results = []

for entry in entries:
    path = checkpoint_root / entry["path"]

    print("\nTesting:", entry["path"], flush=True)

    loaded = None
    model = None
    batch = None
    state = None
    output = None

    try:
        if not path.is_file():
            raise FileNotFoundError(path)

        with path.open("rb") as stream:
            digest = hashlib.file_digest(
                stream, "sha256"
            ).hexdigest()

        if digest.lower() != entry["sha256"].lower():
            raise RuntimeError("Checkpoint hash mismatch")

        gc.collect()
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()

        loaded = load_policy_v4(
            path,
            device="cuda"
        )

        model = loaded.model
        model.eval()

        batch = fixture(
            batch_size=1
        ).to_model_input("cuda")

        state = model.initial_state(
            1, device="cuda"
        )

        timings = []
        action_counts = []
        values = []

        with torch.inference_mode():

            for i in range(35):

                episode_start = torch.tensor(
                    [i == 0],
                    dtype=torch.bool,
                    device="cuda"
                )

                torch.cuda.synchronize()

                started = time.perf_counter()

                output = model.act(
                    batch,
                    state,
                    episode_start=episode_start,
                    validate=(i == 0)
                )

                torch.cuda.synchronize()

                elapsed = (
                    time.perf_counter()-started
                ) * 1000

                output.actions.validate(
                    model.config,
                    candidate_count=int(
                        batch.candidates.mask.shape[1]
                    )
                )

                if not torch.isfinite(
                    output.value
                ).all():
                    raise RuntimeError(
                        "Non-finite policy value"
                    )

                state = output.next_state

                if not torch.isfinite(state.hidden).all():
                    raise RuntimeError("Invalid LSTM hidden state")

                if not torch.isfinite(state.cell).all():
                    raise RuntimeError("Invalid LSTM cell state")

                if i >= 5:
                    timings.append(elapsed)

                    action_counts.append(
                        int(
                            output.actions
                            .micro_action_count[0]
                            .item()
                        )
                    )

                    values.append(
                        float(output.value.flatten()[0].item())
                    )

        ordered = sorted(timings)

        result = {
            "model": entry["path"],
            "status": "PASSED",
            "checkpoint_sha256": digest,
            "parameters": sum(
                p.numel() for p in model.parameters()
            ),
            "warmup_iterations": 5,
            "measured_iterations": len(timings),
            "mean_ms": statistics.mean(timings),
            "median_ms": statistics.median(timings),
            "p95_ms": ordered[
                math.ceil(len(ordered)*0.95)-1
            ],
            "max_ms": max(timings),
            "peak_allocated_mib": (
                torch.cuda.max_memory_allocated()
                / 1024**2
            ),
            "wait_outputs": action_counts.count(0),
            "nonzero_action_outputs": sum(
                n > 0 for n in action_counts
            ),
            "value_min": min(values),
            "value_max": max(values),
            "finite_recurrent_state": True,
            "actions_executed": 0
        }

    except Exception as exc:
        traceback.print_exc()

        result = {
            "model": entry["path"],
            "status": "FAILED",
            "error": str(exc)
        }

    finally:
        del output, state, batch, model, loaded
        gc.collect()
        torch.cuda.empty_cache()

    results.append(result)

    print(
        json.dumps(result, indent=2),
        flush=True
    )

passed = sum(
    r["status"] == "PASSED"
    for r in results
)

report = {
    "version": "FirstLight GPU Policy Smoke Benchmark",
    "source": "upstream_synthetic_test_fixture",
    "upstream_revision": revision,
    "gpu": torch.cuda.get_device_name(0),
    "torch": torch.__version__,
    "cuda": torch.version.cuda,
    "models_tested": len(results),
    "models_passed": passed,
    "results": results,
    "real_replay_verified": False,
    "closed_loop_verified": False,
    "playing_strength_verified": False,
    "live_game_connected": False,
    "game_actions_executed": 0
}

output_path = (
    root / "reports" / "policy-gpu-benchmark.json"
)

output_path.write_text(
    json.dumps(report, indent=2, allow_nan=False),
    encoding="utf-8"
)

print("\n=== POLICY BENCHMARK COMPLETE ===")
print("Models passed:", passed, "/", len(results))
print("Report:", output_path)

sys.exit(0 if passed == 5 else 1)
