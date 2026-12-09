"""Compare recorded vision exports to independent frame annotations."""
from __future__ import annotations

import argparse
from collections import Counter
import json
import math
from pathlib import Path


def load_frames(path):
    frames = {}
    with Path(path).open(encoding="utf-8") as stream:
        for line in stream:
            if not line.strip():
                continue
            row = json.loads(line)
            index = row["frame_index"]
            if type(index) is not int or index < 0 or index in frames:
                raise ValueError(f"Invalid or duplicate frame index: {index}")
            frames[index] = row["state"]
    return frames


def valid_unit(u):
    return (isinstance(u, dict) and type(u.get("cls")) is int and u["cls"] >= 0
            and type(u.get("bel")) is int and u["bel"] in (0, 1)
            and isinstance(u.get("xy"), list) and len(u["xy"]) == 2
            and all(type(x) in (int, float) and math.isfinite(x) for x in u["xy"]))


def match_units(predictions, truth, radius):
    """Maximum-cardinality one-to-one matching by class, side and distance."""
    edges = []
    for p in predictions:
        candidates = []
        if valid_unit(p):
            for j, t in enumerate(truth):
                if p["cls"] == t["cls"] and p["bel"] == t["bel"]:
                    distance = math.dist(p["xy"], t["xy"])
                    if distance <= radius:
                        candidates.append((distance, j))
        edges.append(sorted(candidates))
    assigned = {}
    def augment(i, seen):
        for _, j in edges[i]:
            if j in seen:
                continue
            seen.add(j)
            if j not in assigned or augment(assigned[j], seen):
                assigned[j] = i
                return True
        return False
    for i in range(len(predictions)):
        augment(i, set())
    return [(i, j, math.dist(predictions[i]["xy"], truth[j]["xy"]))
            for j, i in sorted(assigned.items())]


def ratio(n, d):
    return n / d if d else None


def valid_card(value):
    return type(value) is int and value >= 0


def valid_elixir(value):
    return type(value) in (float, int) and math.isfinite(value) and 0 <= value <= 10


def evaluate(predicted, annotated, radius=0.75):
    if not math.isfinite(radius) or radius <= 0 or not annotated:
        raise ValueError("Positive matching radius and annotations are required")
    counts = Counter()
    distance_sum = elixir_error = 0.0
    per_class = {}
    for index, truth in sorted(annotated.items()):
        units = truth.get("unit_infos")
        if not isinstance(units, list) or not all(valid_unit(u) for u in units):
            raise ValueError(f"Invalid truth units at frame {index}")
        p = predicted.get(index, {})
        counts["matched_frames"] += int(index in predicted)
        detections = p.get("unit_infos")
        if not isinstance(detections, list):
            detections = []
        matches = match_units(detections, units, radius)
        counts["tp"] += len(matches)
        counts["fp"] += len(detections) - len(matches)
        counts["fn"] += len(units) - len(matches)
        distance_sum += sum(d for _, _, d in matches)
        matched_p = {i for i, _, _ in matches}
        matched_t = {j for _, j, _ in matches}
        for j, unit in enumerate(units):
            bucket = per_class.setdefault(str(unit["cls"]), Counter())
            bucket["tp" if j in matched_t else "fn"] += 1
        for i, unit in enumerate(detections):
            if i not in matched_p:
                key = str(unit["cls"]) if valid_unit(unit) else "invalid"
                per_class.setdefault(key, Counter())["fp"] += 1
        tc = truth.get("cards")
        pc = p.get("cards")
        if not isinstance(tc, list) or len(tc) != 5 or not all(valid_card(c) for c in tc):
            raise ValueError(f"Invalid truth cards at frame {index}")
        for slot, expected in enumerate(tc):
            counts["card_slots"] += 1
            if isinstance(pc, list) and slot < len(pc) and valid_card(pc[slot]):
                counts["card_observed"] += 1
                counts["card_correct"] += int(pc[slot] == expected)
        if not valid_elixir(truth.get("elixir")):
            raise ValueError(f"Invalid truth elixir at frame {index}")
        if valid_elixir(p.get("elixir")):
            counts["elixir_observed"] += 1
            elixir_error += abs(p["elixir"] - truth["elixir"])
    tp, fp, fn = (counts[k] for k in ("tp", "fp", "fn"))
    return {
        "source": "annotated_recorded_video",
        "annotated_frames": len(annotated),
        "exported_annotated_frames": counts["matched_frames"],
        "frame_coverage": ratio(counts["matched_frames"], len(annotated)),
        "unannotated_export_frames": len(set(predicted) - set(annotated)),
        "matching_radius_cells": radius,
        "unit_tp": tp, "unit_fp": fp, "unit_fn": fn,
        "unit_precision": ratio(tp, tp + fp),
        "unit_recall": ratio(tp, tp + fn),
        "unit_f1": ratio(2 * tp, 2 * tp + fp + fn),
        "mean_matched_position_error_cells": ratio(distance_sum, tp),
        "per_class": {k: {m: v[m] for m in ("tp", "fp", "fn")}
                      for k, v in sorted(per_class.items())},
        "card_slot_accuracy_all": ratio(counts["card_correct"], counts["card_slots"]),
        "card_slot_coverage": ratio(counts["card_observed"], counts["card_slots"]),
        "elixir_mae_observed": ratio(elixir_error, counts["elixir_observed"]),
        "elixir_coverage": ratio(counts["elixir_observed"], len(annotated)),
        "policy_ready": False,
        "live_game_connected": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--predictions", required=True, type=Path)
    parser.add_argument("--annotations", required=True, type=Path)
    parser.add_argument("--radius", type=float, default=0.75)
    args = parser.parse_args()
    print(json.dumps(evaluate(load_frames(args.predictions), load_frames(args.annotations),
                              args.radius), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
