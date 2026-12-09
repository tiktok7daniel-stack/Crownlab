import json
import re
import copy
from pathlib import Path
from collections import Counter

root = Path(__file__).resolve().parents[1]

reports = sorted(
    (root / "reports" / "hud-v31").glob("*/hud-report.json"),
    key=lambda p: p.stat().st_mtime,
    reverse=True
)

if not reports:
    raise FileNotFoundError("Vision V3.1 report not found")

source = reports[0]
data = json.loads(source.read_text(encoding="utf-8-sig"))

assert data["version"] == "Vision V3.1 Offline Fusion"

frames = data["frames"]
arena_frames = [
    f for f in frames
    if f["offline_observation"]["arena_available"]
]

if not arena_frames:
    raise RuntimeError("No arena frames")

def parse_timer(value):
    if not isinstance(value, str):
        return None

    match = re.fullmatch(r"([0-3]):([0-5]\d)", value)

    if not match:
        return None

    return int(match[1]) * 60 + int(match[2])

# Calibration for this recording only.
anchor_frame = arena_frames[0]["frame"]
anchor_timer = parse_timer(
    arena_frames[0]["predictions"]["timer"]
)

if anchor_timer is None:
    raise RuntimeError("Invalid reference timer")

sample_stride = 118

counts = Counter()
records = []

for i, frame in enumerate(arena_frames):
    obs = copy.deepcopy(frame["offline_observation"])
    issues = []

    index = frame["frame"]

    expected = anchor_timer - (
        (index-anchor_frame) / sample_stride
    )

    actual = parse_timer(obs["timer_candidate"])

    if actual is None or abs(actual-expected) > 1:
        obs["timer_candidate"] = None
        issues.append("timer_discontinuity")

    hp = obs["support_hp_candidates"]

    # Offline-only detection of isolated HP anomalies.
    for name, value in list(hp.items()):
        if value is None:
            issues.append("missing_hp:" + name)
            continue

        if 0 < i < len(arena_frames)-1:
            previous = arena_frames[i-1][
                "offline_observation"
            ]["support_hp_candidates"].get(name)

            following = arena_frames[i+1][
                "offline_observation"
            ]["support_hp_candidates"].get(name)

            if (
                previous is not None
                and previous == following
                and value < previous * 0.5
            ):
                hp[name] = None
                issues.append("isolated_hp_anomaly:" + name)

    unknown_cards = sum(
        card is None
        for card in obs["hand_candidates"]
    )

    if unknown_cards:
        issues.append("unknown_hand_cards")

    if obs["next_candidate"] is None:
        issues.append("unknown_next_card")

    elixir = obs["elixir_candidate"]

    if (
        elixir is None
        or not 0 <= elixir["estimated_total"] <= 10
    ):
        obs["elixir_candidate"] = None
        issues.append("invalid_elixir")

    obs["own_king_hp"] = None
    obs["enemy_king_hp"] = None

    obs["validation_issues"] = issues

    obs["candidate_checks_passed"] = not issues

    # Passing preliminary checks is not accuracy validation.
    obs["battle_state_verified"] = False
    obs["accuracy_verified"] = False
    obs["policy_ready"] = False

    counts.update(issues)

    records.append(obs)

    print(
        f"Frame {index} | "
        f"Unknown cards: {unknown_cards} | "
        f"Issues: {issues or 'none'}",
        flush=True
    )

output = root / "reports" / "vision-v32"
output.mkdir(parents=True, exist_ok=True)

report = {
    "version": "Vision V3.2 Offline Validation",
    "source": str(source),
    "input_frames": len(frames),
    "arena_frames": len(arena_frames),
    "excluded_without_arena": len(frames)-len(arena_frames),
    "candidate_checks_passed": sum(
        r["candidate_checks_passed"] for r in records
    ),
    "issues": dict(counts),
    "recording_specific_timer_calibration": True,
    "uses_future_frames_for_hp_audit": True,
    "accuracy_verified": False,
    "policy_ready": False,
    "live_game_connected": False,
    "frames": records
}

path = output / "validated-observations.json"

path.write_text(
    json.dumps(report, indent=2),
    encoding="utf-8"
)

print("\n=== VALIDATION COMPLETE ===")

print(json.dumps({
    k:v for k,v in report.items()
    if k != "frames"
}, indent=2))

print("Report:", path)
