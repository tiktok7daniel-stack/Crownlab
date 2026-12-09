"""Export detections from a local recorded match using pinned KataCR."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys
import time

from integration.vision_audit import audit

ROOT = Path(__file__).resolve().parents[1]
REVISION = "36ceb9fcfbd117c2ce3d97eacee435c1898eb7b8"


def plain(value):
    """Convert NumPy scalars and arrays without importing NumPy."""
    if hasattr(value, "tolist"):
        return plain(value.tolist())
    if isinstance(value, dict):
        return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [plain(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if value is None or type(value) in (str, int, float, bool):
        return value
    raise TypeError(f"Unsupported export value: {type(value).__name__}")


def compact_state(state):
    """Keep observable estimates only; omit health-bar and body image crops."""
    units = state.get("unit_infos")
    return plain({
        "time": state.get("time"),
        "elixir": state.get("elixir"),
        "cards": state.get("cards"),
        "unit_infos": [
            {key: unit.get(key) for key in ("xy", "cls", "bel")}
            for unit in units
        ] if isinstance(units, list) else None,
    })


def percentile(values, fraction):
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(0, math.ceil(len(ordered) * fraction) - 1)]


def summarize(rows, skipped):
    times = [r["processing_ms"] for r in rows]
    valid = sum(r["audit"]["structurally_valid"] for r in rows)
    return {"frames_exported": len(rows), "frames_structurally_valid": valid,
            "frames_structurally_invalid": len(rows) - valid,
            "frames_skipped_by_upstream": skipped,
            "mean_processing_ms": sum(times) / len(times) if times else None,
            "p95_processing_ms": percentile(times, 0.95),
            "policy_ready": False, "live_game_connected": False}


def export(video, output, kata_root, stride, max_frames):
    if not video.is_file() or video.suffix.lower() not in {".mp4", ".mov", ".mkv", ".avi", ".webm"}:
        raise ValueError("A local recorded video file is required")
    if stride < 1 or max_frames < 1:
        raise ValueError("Stride and maximum frame count must be positive")
    revision = subprocess.check_output(
        ["git", "-C", str(kata_root), "rev-parse", "HEAD"], text=True).strip()
    if revision != REVISION:
        raise RuntimeError(f"Unexpected KataCR revision: {revision}")
    if not (kata_root / "katacr/policy/perceptron/sar_builder.py").is_file():
        raise RuntimeError("KataCR source not found")
    for filename in ("runs/detector1_v0.7.13.pt", "runs/detector2_v0.7.13.pt",
                     "logs/CardClassification-checkpoints"):
        if not (kata_root / filename).exists():
            raise RuntimeError(f"Missing upstream model resource: {filename}")

    sys.path.insert(0, str(kata_root))
    import cv2
    from katacr.policy.perceptron.sar_builder import SARBuilder

    capture = cv2.VideoCapture(str(video))
    if not capture.isOpened():
        capture.release()
        raise RuntimeError("Could not decode recorded video")
    rows = []
    skipped = 0
    frame_index = -1
    sampled = 0
    try:
        fps = float(capture.get(cv2.CAP_PROP_FPS))
        if not math.isfinite(fps) or fps <= 0:
            raise RuntimeError("Video does not report a valid frame rate")
        with video.open("rb") as stream:
            video_hash = hashlib.file_digest(stream, "sha256").hexdigest()
        builder = SARBuilder()
        output.mkdir(parents=True, exist_ok=False)
        with (output / "states.jsonl").open("x", encoding="utf-8") as stream:
            while sampled < max_frames:
                ok, image = capture.read()
                if not ok:
                    break
                frame_index += 1
                if frame_index % stride:
                    continue
                sampled += 1
                start = time.perf_counter()
                if builder.update(image) is None:
                    skipped += 1
                    continue
                state, _, _, _ = builder.get_sar(verbose=False)
                elapsed = (time.perf_counter() - start) * 1000
                state = compact_state(state)
                row = {"frame_index": frame_index, "nominal_video_ms": frame_index / fps * 1000,
                       "processing_ms": elapsed, "state": state, "audit": audit(state)}
                stream.write(json.dumps(row, allow_nan=False) + "\n")
                rows.append(row)
        summary = summarize(rows, skipped)
        summary.update({"source": "local_recorded_video", "video_sha256": video_hash,
                        "katacr_revision": revision, "nominal_fps": fps, "stride": stride,
                        "frames_sampled": sampled, "completed_export": True})
        (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(summary, indent=2))
        return 0 if rows else 2
    finally:
        capture.release()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path, help="New output directory")
    parser.add_argument("--kata-root", type=Path, default=ROOT / "upstream/katacr")
    parser.add_argument("--stride", type=int, default=3)
    parser.add_argument("--max-frames", type=int, default=300)
    args = parser.parse_args()
    return export(args.video.resolve(), args.output.resolve(), args.kata_root.resolve(),
                  args.stride, args.max_frames)


if __name__ == "__main__":
    raise SystemExit(main())
