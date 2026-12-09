"""Validate annotated offline replay observations with the upstream contract.

This module does not reconstruct missing state, run a model or control a game.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = ROOT / "upstream" / "firstlight"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate_record(record, contract_factory):
    require(isinstance(record, dict), "Expected annotated record")
    require(record.get("source") == "annotated_offline_replay", "Only annotated offline replay input is accepted")
    raw = record.get("observation")
    require(isinstance(raw, dict), "Missing observation object")
    require(raw.get("tier") == "fair", "Expected FAIR observation")
    require(raw.get("owner") in (0, 1) and type(raw["owner"]) is int, "Missing actor owner")
    for field in ("version", "tick", "time", "phase", "players", "towers", "entities", "events",
                  "action_mask", "terminal", "ruleset_id", "episode_id"):
        require(field in raw and raw[field] is not None, f"Missing required field: {field}")
    require(type(raw["tick"]) is int and raw["tick"] >= 0, "Invalid tick")
    require(isinstance(raw["time"], dict) and all(k in raw["time"] for k in ("elapsed_ms", "tick_ms", "elixir_multiplier")), "Missing explicit time semantics")
    players = raw["players"]
    require(isinstance(players, list) and len(players) == 2 and all(isinstance(p, dict) for p in players), "Expected two player records")
    require({p.get("owner") for p in players} == {0, 1}, "Expected both player owners")
    actor = next(p for p in players if p["owner"] == raw["owner"])
    other = next(p for p in players if p["owner"] != raw["owner"])
    require(actor.get("private_state_visible") is True, "Missing actor state")
    require(isinstance(actor.get("hand"), list) and len(actor["hand"]) == 4, "Expected four annotated actor hand slots")
    require(isinstance(actor.get("deck"), list) and len(actor["deck"]) == 8, "Expected eight annotated actor deck cards")
    require(actor.get("elixir_exact") is not None, "Missing annotated actor elixir")
    require(not other.get("private_state_visible"), "Opponent private state is not allowed")
    require(not any(other.get(k) for k in ("hand", "deck", "cycle", "ability_runtime_states", "evolution_runtime_states")), "Opponent private fields are not allowed")
    require(other.get("elixir_exact") is None and other.get("next_card") is None, "Opponent private elixir or next card is not allowed")
    towers = raw["towers"]
    require(isinstance(towers, list) and len(towers) == 6 and all(isinstance(t, dict) for t in towers), "Expected six annotated towers")
    for tower in towers:
        for field in ("entity_id", "owner", "tower_kind", "position", "hitpoints", "max_hitpoints", "active"):
            require(field in tower and tower[field] is not None, f"Missing tower field: {field}")
        require(tower["owner"] in (0, 1), "Invalid tower owner")
        require(tower["tower_kind"] == "king" or tower.get("tower_troop_id") is not None, "Missing side tower troop ID")
    for owner in (0, 1):
        side = [t for t in towers if t["owner"] == owner]
        require(len(side) == 3 and sum(t["tower_kind"] == "king" for t in side) == 1, "Expected one king and two side towers per owner")
    require(len({t["entity_id"] for t in towers}) == 6, "Duplicate tower identity")
    mask = raw["action_mask"]
    require(isinstance(mask, dict) and all(k in mask for k in ("kinds", "hand_slots", "placement_masks")), "Missing annotated legality mask")
    return contract_factory(raw)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record", type=Path)
    args = parser.parse_args()
    if not (UPSTREAM / "native_runner" / "contracts.py").is_file():
        parser.error("FirstLight source missing; run scripts/prepare_source.ps1")
    sys.path.insert(0, str(UPSTREAM))
    from native_runner.contracts import ObservationV1
    record = json.loads(args.record.read_text(encoding="utf-8"))
    validated = validate_record(record, ObservationV1.from_mapping)
    print(json.dumps({"contract_valid": True, "tick": validated.tick,
                      "owner": validated.owner, "policy_ready": False,
                      "live_game_connected": False}, indent=2))


if __name__ == "__main__":
    main()
