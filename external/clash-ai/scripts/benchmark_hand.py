"""Compute labelled hand metrics on the preserved phone frames and matched resizes."""
from __future__ import annotations

from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cv2
import numpy as np

from clashai import battle, hand
from clashai.analysis import PHONE_LABELS, ROOT, load_profile


def measure(frames, examples, recognizer, *, duplicates):
    counts = Counter()
    by_slot = [Counter() for _ in range(4)]
    times, elixir_errors, misses = [], [], []
    for frame, (number, expected) in zip(frames, examples.items(), strict=True):
        before = time.perf_counter()
        slots = recognizer.read(frame, reject_duplicates=duplicates)
        times.append((time.perf_counter() - before) * 1000)
        cards = [slot.card for slot in slots]
        counts["correct_hands"] += cards == expected["hand"]
        recognized = [card for card in cards if card is not None]
        counts["duplicate_hands"] += len(set(recognized)) < len(recognized)
        for i, (slot, card) in enumerate(zip(slots, expected["hand"], strict=True)):
            metrics = {"correct": int(slot.card == card), "visible": int(card is not None),
                       "visible_correct": int(card is not None and slot.card == card),
                       "unknown_visible": int(slot.card is None and card is not None),
                       "false_accept": int(slot.card is not None and slot.card != card)}
            by_slot[i].update(metrics)
            counts.update(metrics)
            counts["readiness_correct"] += slot.ready == expected["ready"][i]
            if slot.card != card:
                misses.append(dict(frame=int(number), slot=i + 1, expected=card, result=slot.card,
                                   best=slot.candidates[0], margin=slot.margin, status=slot.status))
        elixir_errors.append(abs(battle.read_elixir(frame) - expected["elixir"]))
    return {"frames": len(frames), "slots": 4 * len(frames), **counts,
            "by_slot": list(map(dict, by_slot)), "elixir_within_one": sum(int(e <= 1) for e in elixir_errors),
            "elixir_mean_abs_error_vs_displayed_integer": round(float(np.mean(elixir_errors)), 3),
            "hand_ms_p50": round(float(np.median(times)), 3),
            "hand_ms_p95": round(float(np.percentile(times, 95)), 3), "misses": misses}


def main():
    spec = json.loads(PHONE_LABELS.read_text(encoding="utf-8-sig"))
    assert not (spec["calibration"].keys() & spec["evaluation"].keys())
    folder = ROOT / spec["evidence"]
    provenance = {}
    files = set(spec["calibration"]) | set(spec["evaluation"]) | set(spec["transitions"])

    def read(number):
        path = folder / f"frame_{int(number):05}.png"
        img = cv2.imread(str(path))
        if img is None:
            raise OSError(f"Missing evidence frame: {path}")
        return img

    for number in sorted(files, key=int):
        path = folder / f"frame_{int(number):05}.png"
        with path.open("rb") as stream:
            provenance[path.name] = hashlib.file_digest(stream, "sha256").hexdigest()
    full = [read(number) for number in spec["evaluation"]]
    original = hand.HandRecognizer(threshold=0.45, margin=0)
    fixed = load_profile("phone")
    # Keep the trained vectors fixed while changing only evaluation trim.
    fixed_trim = load_profile("phone")
    fixed_trim.proportional = False
    report = {"status": "VERIFIED", "source": spec["evidence"], "ground_truth": str(PHONE_LABELS.relative_to(ROOT)),
              "scope": spec["notes"], "calibration_frames": len(spec["calibration"]), "cases": {}, "evidence_sha256": provenance}
    for size in (1280, 1920, 2688):
        frames = full if size == 1280 else [
            cv2.resize(img, (round(img.shape[1] * size / img.shape[0]), size), interpolation=cv2.INTER_LINEAR)
            for img in full
        ]
        report["cases"][str(size)] = {"source": "historical capture" if size == 1280 else "matched offline upscale",
            "legacy": measure(frames, spec["evaluation"], original, duplicates=False),
            "phone": measure(frames, spec["evaluation"], fixed, duplicates=True),
            "phone_fixed_trim": measure(frames, spec["evaluation"], fixed_trim, duplicates=True)}
    transition_rows = []
    for number, labels in spec["transitions"].items():
        readings = fixed.read(read(number))
        transition_rows.append(dict(frame=int(number), expected=labels,
            cards=[r.card for r in readings], states=[r.status for r in readings]))
    report["transitions"] = transition_rows
    output = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "reports" / "CARD_RECOGNITION_BENCHMARK.json"
    output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    for size, data in report["cases"].items():
        for label in ("legacy", "phone", "phone_fixed_trim"):
            metrics = data[label]
            print(size, label, {k: metrics[k] for k in ("visible_correct", "visible", "false_accept",
                "duplicate_hands", "correct_hands", "frames", "readiness_correct", "elixir_within_one")})


if __name__ == "__main__":
    main()
