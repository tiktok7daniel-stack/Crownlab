"""Benchmark the pinned FirstLight policy on independently annotated offline records."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import statistics
import subprocess
import sys
import time

from integration.replay_observation import validate_record

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = ROOT / "upstream/firstlight"
REVISION = "4c82496ad5af49a3c7ea2392f26ff7bac33d9707"


def latency_stats(values):
    if not values:
        return {"samples": 0, "mean_ms": None, "median_ms": None,
                "p95_ms": None, "max_ms": None}
    if any(not math.isfinite(v) or v < 0 for v in values):
        raise ValueError("Invalid latency sample")
    ordered = sorted(values)
    return {"samples": len(values), "mean_ms": statistics.mean(values),
            "median_ms": statistics.median(values),
            "p95_ms": ordered[math.ceil(0.95 * len(values)) - 1],
            "max_ms": ordered[-1]}


def verified_checkpoint(model_id, root=ROOT):
    root = Path(root).resolve()
    upstream = root / "upstream/firstlight"
    registry = json.loads((root / "config/models.json").read_text(encoding="utf-8"))
    model = next((m for m in registry["models"] if m["id"] == model_id), None)
    if not model or model["runtime"] != "firstlight-original" or model["card_data"] != "15.535":
        raise ValueError("Only original FirstLight release checkpoints are supported")
    path = (root / model["path"]).resolve()
    checkpoint_root = upstream / "checkpoints"
    if not path.is_relative_to(checkpoint_root):
        raise ValueError("Checkpoint is outside the release directory")
    relative = path.relative_to(checkpoint_root).as_posix()
    manifest = json.loads((checkpoint_root / "manifest.json").read_text(encoding="utf-8"))
    entry = next((m for m in manifest["models"] if m["path"] == relative), None)
    if not entry or not path.is_file() or path.stat().st_size != entry["bytes"]:
        raise ValueError("Checkpoint is missing or does not match the release size")
    with path.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != entry["sha256"]:
        raise ValueError("Checkpoint SHA-256 mismatch")
    return path, actual


def validate_schedule(observations, first=90, step=5):
    if not observations or observations[0].tick != 0:
        raise ValueError("An initial tick-zero observation is required")
    base = observations[0]
    previous = -1
    decisions = []
    for obs in observations:
        if obs.owner != base.owner or obs.ruleset_id != base.ruleset_id or obs.episode_id != base.episode_id:
            raise ValueError("Observation identity changed within the episode")
        if obs.tick <= previous:
            raise ValueError("Observation ticks must strictly increase")
        if obs.terminal.ended or obs.truncated:
            raise ValueError("Terminal or truncated observations are not benchmark inputs")
        previous = obs.tick
        if obs.tick >= first:
            decisions.append(obs.tick)
    if not decisions or decisions != list(range(first, decisions[-1] + 1, step)):
        raise ValueError("Missing or irregular policy decision ticks")
    return len(decisions)


def benchmark(record_path, model_id, device, warmup):
    if warmup < 0:
        raise ValueError("Warmup must be nonnegative")
    revision = subprocess.check_output(
        ["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"], text=True).strip()
    if revision != REVISION:
        raise ValueError("Unexpected upstream revision")
    path, digest = verified_checkpoint(model_id)
    sys.path.insert(0, str(UPSTREAM))
    import torch
    from native_runner.contracts import EpisodeConfigV1, ObservationV1
    from native_runner.training.v4.expert import FIRST_POLICY_DECISION_TICK, POLICY_DECISION_TICKS
    from native_runner.training.v4.policy_session import load_policy_v4
    from native_runner.training.v4.serve_policy import PolicyService

    torch.set_num_threads(1)
    if device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA unavailable; no implicit CPU fallback")
    data = json.loads(Path(record_path).read_text(encoding="utf-8"))
    if data.get("source") != "annotated_offline_replay":
        raise ValueError("Only annotated offline replay records are supported")
    episode = EpisodeConfigV1.from_mapping(data["episode"])
    if episode.tick_ms != 50 or episode.decision_hz != 20.0 / POLICY_DECISION_TICKS:
        raise ValueError("Episode timing does not match the pinned V4 policy")
    raw = data["observations"]
    observations = [validate_record({"source": data["source"], "observation": item},
                                    ObservationV1.from_mapping) for item in raw]
    count = validate_schedule(observations, FIRST_POLICY_DECISION_TICK, POLICY_DECISION_TICKS)
    if observations[0].ruleset_id != episode.ruleset_id:
        raise ValueError("Episode and observation rulesets differ")
    if count <= warmup:
        raise ValueError("Not enough decisions after benchmark warmup")
    initial = data["initial_elixir"]
    if set(initial) != {"0", "1"} or any(type(v) not in (int, float) or not 0 <= v <= 10 for v in initial.values()):
        raise ValueError("Explicit initial elixir for both players is required")
    load_start = time.perf_counter()
    loaded = load_policy_v4(path, device=device)
    load_ms = (time.perf_counter() - load_start) * 1000
    if loaded.checkpoint_sha256 != digest:
        raise RuntimeError("Loaded checkpoint identity changed")
    service = PolicyService(loaded, device=device, sample=False)
    inference, total = [], []
    index = 0
    try:
        service.handle({"op": "start", "episode": data["episode"],
                        "observation": raw[0], "initial_elixir": initial})
        for item, obs in zip(raw[1:], observations[1:]):
            if obs.tick < FIRST_POLICY_DECISION_TICK:
                service.handle({"op": "observe", "observation": item})
                continue
            started = time.perf_counter()
            result = service.handle({"op": "act", "observation": item})
            elapsed = (time.perf_counter() - started) * 1000
            if result.get("ok") is not True:
                raise RuntimeError("Policy request failed")
            if index >= warmup:
                inference.append(float(result["inference_ms"]))
                total.append(elapsed)
            index += 1
    finally:
        service.end()
    return {"source": "annotated_offline_replay", "evaluation": "open_loop_latency_only",
            "model_id": model_id, "checkpoint_sha256": digest, "upstream_revision": revision,
            "device": device, "gpu": torch.cuda.get_device_name(0) if device == "cuda" else None,
            "checkpoint_load_ms": load_ms, "warmup_decisions": warmup,
            "inference": latency_stats(inference), "request_total": latency_stats(total),
            "decision_interval_ticks": POLICY_DECISION_TICKS, "decision_hz": episode.decision_hz,
            "live_game_connected": False, "game_actions_executed": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", required=True, type=Path)
    parser.add_argument("--model", default="general")
    parser.add_argument("--device", choices=["cpu", "cuda"], default="cpu")
    parser.add_argument("--warmup", type=int, default=5)
    args = parser.parse_args()
    print(json.dumps(benchmark(args.record, args.model, args.device, args.warmup),
                     indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
