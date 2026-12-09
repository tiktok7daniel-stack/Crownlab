import sys
import re
import json
import hashlib
from pathlib import Path
from collections import defaultdict, Counter

root = Path(__file__).resolve().parents[1]
upstream = root / "upstream" / "firstlight"

sys.path.insert(0, str(upstream))

from native_runner.card_specs import build_card_catalog
from native_runner.card_names import CARD_NAMES

print("=== REPLAY OBSERVATION ADAPTER V1 ===")

reports = sorted(
    (root / "reports" / "official-replay").glob(
        "*/unified-observations.json"
    ),
    key=lambda p: p.stat().st_mtime,
    reverse=True
)

if not reports:
    raise RuntimeError("Unified replay report missing")

source = reports[0]
data = json.loads(source.read_text(encoding="utf-8-sig"))

if data["version"] != "Unified Official Replay V1":
    raise RuntimeError("Unsupported observation format")

catalog = build_card_catalog()

print("Catalog release:", catalog.source_release)
print("Catalog cards:", len(catalog.specs))

def normalize(name):
    return re.sub(
        r"[^a-z0-9]",
        "",
        name.lower()
    )

lookup = defaultdict(list)

for spec in catalog.specs:
    lookup[normalize(spec.name)].append(spec)

display_lookup = defaultdict(list)

for card_id, names in CARD_NAMES.items():
    spec = catalog.by_id.get(card_id)

    if spec is not None:
        display_lookup[normalize(names[1])].append(spec)

archers = display_lookup.get("archers", [])

if len(archers) != 1 or archers[0].card_id != 26000001:
    raise RuntimeError("Archers catalog verification failed")

print("[VERIFIED] Archers ->", archers[0].card_id)
print("Display names:", len(display_lookup))

mapped_names = {}
unresolved = Counter()

def map_card(candidate):

    if candidate is None:
        return None

    name = candidate["name"]
    key = normalize(name)
    matches = (
        display_lookup.get(key)
        or lookup.get(key, [])
    )

    if len(matches) != 1:
        unresolved[name] += 1

        return {
            "vision_name": name,
            "card_id": None,
            "confidence": candidate["confidence"],
            "catalog_match": False
        }

    spec = matches[0]

    mapped_names[name] = {
        "card_id": spec.card_id,
        "catalog_name": spec.name,
        "catalog_elixir_cost": spec.elixir_cost
    }

    return {
        "vision_name": name,
        "card_id": spec.card_id,
        "catalog_name": spec.name,
        "catalog_elixir_cost": spec.elixir_cost,
        "confidence": candidate["confidence"],
        "catalog_match": True
    }

records = []

for frame in data["frames"]:

    hand = [
        map_card(card)
        for card in frame["hand_candidates"]
    ]

    next_card = map_card(
        frame["next_candidate"]
    )

    hp = {
        name: prediction["value"]
        for name, prediction
        in frame["tower_hp_candidates"].items()
    }

    hp.setdefault("own_king", None)

    issues = [
        "unverified_arena_state",
        "unverified_ruleset",
        "missing_complete_episode_state"
    ]

    if any(
        c is None or c["card_id"] is None
        for c in hand
    ):
        issues.append("incomplete_hand_mapping")

    if data["recording_mode"] == "tutorial":
        timer = None
        issues.append("tutorial_recording")
    else:
        timer = frame["timer_candidate"]

    record = {
        "frame": frame["frame"],
        "time_seconds": frame["time_seconds"],
        "hand": hand,
        "next_card": next_card,
        "elixir_candidate": frame["elixir_candidate"],
        "tower_hp_candidates": hp,
        "timer_candidate": timer,
        "arena_detections_unverified": (
            frame["arena_detections"]
        ),
        "manual_reference": frame["manual_reference"],
        "validation_issues": issues,
        "policy_ready": False
    }

    records.append(record)

complete = sum(
    len(f["hand"]) == 4
    and all(
        c is not None
        and c["card_id"] is not None
        for c in f["hand"]
    )
    for f in records
)

with source.open("rb") as stream:
    digest = hashlib.file_digest(
        stream, "sha256"
    ).hexdigest()

report = {
    "version": "Replay Observation Adapter V2",
    "source": str(source),
    "source_sha256": digest,
    "catalog_release": catalog.source_release,
    "catalog_specs_hash": catalog.specs_hash,
    "catalog_size": len(catalog.specs),
    "frames_processed": len(records),
    "frames_with_mapped_hand": complete,
    "mapped_card_names": mapped_names,
    "unresolved_card_names": dict(unresolved),
    "accuracy_verified": False,
    "current_game_ruleset_verified": False,
    "policy_ready": False,
    "live_game_connected": False,
    "actions_executed": 0,
    "frames": records
}

output = root / "reports" / "observation-adapter"
output.mkdir(parents=True, exist_ok=True)

path = output / "adapter-report-v2.json"

path.write_text(
    json.dumps(report, indent=2, allow_nan=False),
    encoding="utf-8"
)

print("\n=== CARD MAPPING ===")

for name, entry in sorted(mapped_names.items()):
    print(
        name,
        "->",
        entry["card_id"],
        "|",
        entry["catalog_name"]
    )

print("\n=== ADAPTER COMPLETE ===")

print(json.dumps({
    k: v
    for k, v in report.items()
    if k != "frames"
}, indent=2))

print("Report:", path)
