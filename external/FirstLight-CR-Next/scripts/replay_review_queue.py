"""Build a local, read-only review queue from recorded replay observations.

Inspired by ClashFarmer-Learning's human-reviewed inbox, not its action rules.
No device access, network uploads, or policy execution.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path


def build_queue(report, source_sha256):
    frames = report.get("frames")
    if not isinstance(frames, list) or not frames:
        raise ValueError("Expected a non-empty frames list")
    if report.get("live_game_connected") is not False:
        raise ValueError("Only recorded replay reports are accepted")
    rows = []
    seen = set()
    for f in frames:
        index = f["frame"]
        if type(index) is not int or index < 0 or index in seen:
            raise ValueError("Invalid or duplicate frame index")
        seen.add(index)
        seconds = f["time_seconds"]
        if type(seconds) not in (int, float) or not math.isfinite(seconds) or seconds < 0:
            raise ValueError("Invalid frame time")
        hand = f.get("hand")
        if not isinstance(hand, list) or len(hand) != 4:
            raise ValueError("Expected four hand slots")
        reasons = []
        missing = [i + 1 for i, card in enumerate(hand)
                   if not isinstance(card, dict) or type(card.get("card_id")) is not int
                   or card["card_id"] <= 0]
        if missing:
            reasons.append("incomplete_hand_mapping")
        next_card = f.get("next_card")
        if not isinstance(next_card, dict) or type(next_card.get("card_id")) is not int or next_card["card_id"] <= 0:
            reasons.append("next_card_unresolved")
        hp = f.get("tower_hp_candidates")
        if not isinstance(hp, dict):
            raise ValueError("Expected tower HP candidate mapping")
        if not hp or any(v is None for v in hp.values()):
            reasons.append("tower_hp_missing")
        if f.get("manual_reference") is not None:
            reasons.append("manual_reference_available")
        if reasons:
            rows.append({"frame": index, "time_seconds": seconds,
                         "reasons": reasons, "missing_hand_slots": missing,
                         "review_status": "pending", "verified": False})
    rows.sort(key=lambda row: row["frame"])
    return {"version": "Replay Review Queue V1",
            "source_sha256": source_sha256,
            "frames_scanned": len(frames),
            "frames_queued": len(rows),
            "reason_counts": {reason: sum(reason in r["reasons"] for r in rows)
                              for reason in sorted({s for r in rows for s in r["reasons"]})},
            "items": rows, "accuracy_verified": False, "policy_ready": False,
            "live_game_connected": False, "actions_executed": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adapter", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    raw = args.adapter.read_bytes()
    queue = build_queue(json.loads(raw.decode("utf-8-sig")), hashlib.sha256(raw).hexdigest())
    args.out.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive creation preserves earlier human reviews and the source.
    with args.out.open("x", encoding="utf-8") as stream:
        json.dump(queue, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print("REPLAY REVIEW QUEUE COMPLETE")
    print(json.dumps({k: v for k, v in queue.items() if k != "items"}, indent=2))
    print("Report:", args.out)


if __name__ == "__main__":
    main()
