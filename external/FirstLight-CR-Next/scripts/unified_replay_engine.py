import sys
import re
import json
import time
import hashlib
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[1]
run_id = str(time.time_ns())

video = Path(
    r"C:\Users\tikto\Videos\Screen Recordings\cr.mp4"
)

if not video.is_file():
    raise FileNotFoundError(video)

print("=== UNIFIED REPLAY ENGINE ===", flush=True)

def read_json(path):
    return json.loads(
        path.read_text(encoding="utf-8-sig")
    )

def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(
            stream, "sha256"
        ).hexdigest()

# Select the previously tested official recording report.

matches = []

for path in (
    root / "reports" / "official-vision"
).glob("*/report-v2.json"):

    data = read_json(path)

    if (
        data.get("frames_processed") == 60
        and data.get("baseline_count") == 2380
        and data.get("merged_count") == 800
    ):
        matches.append((path, data))

if not matches:
    raise RuntimeError("Official arena report not found")

arena_path, arena = matches[0]

if any(data != arena for _, data in matches):
    raise RuntimeError("Ambiguous arena reports")

frames = {
    f["frame"]: f
    for f in arena["frames"]
}

if sorted(frames) != list(range(0, 1800, 30)):
    raise RuntimeError("Unexpected frame sequence")

print("[READY] Arena observations:", len(frames))

# Reuse the successful HP calibration profile.

profiles = sorted(
    (
        root / "reports" / "official-hp-calibration"
    ).glob("*/hp-calibration.json"),
    key=lambda p: p.stat().st_mtime,
    reverse=True
)

if not profiles:
    raise RuntimeError("HP calibration missing")

profile_path = profiles[0]
profile = read_json(profile_path)

if Path(profile["source"]).resolve() != video.resolve():
    raise RuntimeError("Calibration video mismatch")

rois = profile["rois"]

print("[READY] HP calibration profile")

# Extend the existing working HUD script.
# Preserve the original script and the original UI.

source = root / "scripts" / "official_hud_test.py"
target = root / "scripts" / "official_replay_hud.py"

code = source.read_text(encoding="utf-8-sig")

def replace_once(text, old, new):
    if text.count(old) != 1:
        raise RuntimeError("Unexpected source: " + old)
    return text.replace(old, new)

code = replace_once(
    code,
    'root / "reports" / "official-hud" / run_id',
    'root / "reports" / "official-replay-hud" / run_id'
)

code = replace_once(
    code,
    'run_id = str(time.time_ns())',
    'run_id = ' + repr(run_id)
)

extension = f'''
manual_references = references.copy()

references = {{
    index: manual_references.get(index)
    for index in {sorted(frames)!r}
}}

calibrated_rois = {rois!r}

def calibrated_crops(frame):
    h, w = frame.shape[:2]
    result = {{}}

    for name, bounds in calibrated_rois.items():
        x1, y1, x2, y2 = bounds

        x1 = round(x1 * w / 624)
        x2 = round(x2 * w / 624)
        y1 = round(y1 * h / 1400)
        y2 = round(y2 * h / 1400)

        crop_image = frame[y1:y2, x1:x2].copy()

        if crop_image.size:
            result[name] = crop_image

    return result

def crop(frame, key):
'''

code = replace_once(
    code,
    "def crop(frame, key):",
    extension
)

pattern = (
    r"(?ms)^            crops = \{\n"
    r".*?^            \}"
)

code, count = re.subn(
    pattern,
    "            crops = calibrated_crops(frame)",
    code
)

if count != 1:
    raise RuntimeError("Cannot locate HP crop block")

compile(code, str(target), "exec")

target.write_text(
    code,
    encoding="utf-8"
)

print("\n=== PROCESSING ALL HUD FRAMES ===", flush=True)

subprocess.run(
    [sys.executable, "-u", str(target)],
    cwd=root,
    check=True
)

hud_path = (
    root / "reports" / "official-replay-hud"
    / run_id / "hud-report.json"
)

hud = read_json(hud_path)

hud_frames = {
    f["frame"]: f
    for f in hud["frames"]
}

if set(hud_frames) != set(frames):
    raise RuntimeError("Arena/HUD frame mismatch")

def card_candidate(value):
    if not isinstance(value, (list, tuple)):
        return None

    if len(value) != 2:
        return None

    name, confidence = value

    if float(confidence) < 80:
        return None

    return {
        "name": name,
        "confidence": float(confidence) / 100
    }

records = []

for index, arena_frame in sorted(frames.items()):

    hud_frame = hud_frames[index]
    p = hud_frame["predictions"]

    hand = [
        card_candidate(card)
        for card in p.get("hand", [])
    ]

    if len(hand) != 4:
        hand = [None] * 4

    timer = p.get("timer")

    if timer in (None, "None", ""):
        timer = None

    records.append({
        "frame": index,
        "time_seconds": arena_frame["time_seconds"],
        "arena_detections": arena_frame["detections"],
        "hand_candidates": hand,
        "next_candidate": card_candidate(p.get("next")),
        "elixir_candidate": p.get("elixir"),
        "timer_candidate": timer,
        "tower_hp_candidates": p.get("tower_hp", {}),
        "raw_hud_predictions": p,
        "manual_reference": hud_frame.get("reference"),
        "hud_errors": hud_frame.get("errors", {}),
        "accuracy_verified": False,
        "policy_ready": False
    })

output = (
    root / "reports" / "official-replay" / run_id
)

output.mkdir(parents=True, exist_ok=True)

report = {
    "version": "Unified Official Replay V1",
    "video": str(video),
    "video_sha256": sha256(video),
    "arena_report": str(arena_path),
    "arena_report_sha256": sha256(arena_path),
    "hud_report": str(hud_path),
    "calibration_profile": str(profile_path),
    "recording_mode": "tutorial",
    "arena_source_selected_by_run_signature": True,
    "arena_video_hash_verified": False,
    "frames_fused": len(records),
    "arena_detections": sum(
        len(f["arena_detections"])
        for f in records
    ),
    "frames_with_hud_errors": sum(
        bool(f["hud_errors"])
        for f in records
    ),
    "complete_hand_candidates": sum(
        all(c is not None for c in f["hand_candidates"])
        for f in records
    ),
    "accuracy_verified": False,
    "policy_ready": False,
    "live_game_connected": False,
    "game_actions_executed": 0,
    "frames": records
}

path = output / "unified-observations.json"

path.write_text(
    json.dumps(report, indent=2, allow_nan=False),
    encoding="utf-8"
)

print("\n=== UNIFIED REPLAY ENGINE COMPLETE ===")

print(json.dumps({
    k: v
    for k, v in report.items()
    if k != "frames"
}, indent=2))

print("Report:", path)
