"""Audit JSON exports from KataCR StateBuilder without inventing game state."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def integer(value):
    return type(value) is int


def audit(state):
    if not isinstance(state, dict):
        raise ValueError("Expected a JSON state object")
    errors = []
    time = state.get("time")
    elixir = state.get("elixir")
    cards = state.get("cards")
    units = state.get("unit_infos")
    if not number(time) or time < 0:
        errors.append("Invalid elapsed seconds")
    if not integer(elixir) or not 0 <= elixir <= 10:
        errors.append("Missing or invalid integer elixir estimate")
    if not isinstance(cards, list) or len(cards) != 5 or any(not integer(c) or c < 0 for c in cards):
        errors.append("Expected five nonnegative classifier indices (next card, four hand cards)")
    if not isinstance(units, list):
        errors.append("Missing unit list")
        units = []
    for i, unit in enumerate(units):
        if not isinstance(unit, dict):
            errors.append(f"Unit {i}: expected object")
            continue
        xy = unit.get("xy")
        if not isinstance(xy, list) or len(xy) != 2 or not all(number(v) for v in xy):
            errors.append(f"Unit {i}: missing finite cell position")
        if not integer(unit.get("cls")) or unit["cls"] < 0:
            errors.append(f"Unit {i}: missing classifier identity")
        if type(unit.get("bel")) is not int or unit["bel"] not in (0, 1):
            errors.append(f"Unit {i}: missing side label")
    return {
        "source": "katacr-recorded-state",
        "structurally_valid": not errors,
        "unit_count": len(units),
        "errors": errors,
        "available": ["elapsed_seconds", "classifier_card_indices", "integer_elixir_estimate",
                      "unit_classes", "unit_side_labels", "cell_positions"],
        "requires_independent_validation": [
            "card index to game ID mapping for the chosen ruleset",
            "side and coordinate orientation",
            "exact tick and time semantics",
            "actor deck, card forms and legal action masks",
            "tower identities, hitpoints and max hitpoints",
            "stable entity identity and semantic runtime features",
            "initial episode configuration and provenance"
        ],
        "policy_ready": False,
        "live_game_connected": False
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("state", type=Path, help="Local JSON export of a recorded KataCR state")
    args = parser.parse_args()
    result = audit(json.loads(args.state.read_text(encoding="utf-8")))
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0 if result["structurally_valid"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
