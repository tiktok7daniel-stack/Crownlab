import ast
import sys
import json
import hashlib
import time
from pathlib import Path
from dataclasses import replace

root = Path(__file__).resolve().parents[1]
upstream = root / "upstream" / "firstlight"

sys.path.insert(0, str(upstream))

import torch

from native_runner.training.v4.factory import (
    production_semantic_bundle
)

from native_runner.training.v4.tensorizer import (
    UniversalObservationTensorizerV4
)

from native_runner.training.v4.policy_session import (
    load_policy_v4,
    PolicySessionV4
)

from native_runner.match_factory import STANDARD_DECK

assert torch.cuda.is_available()

torch.set_num_threads(1)

print("=== STRUCTURED POLICY TEST ===")
print("GPU:", torch.cuda.get_device_name(0))

fixture_path = (
    upstream / "native_runner" / "tests"
    / "test_training_v4_tensorizer.py"
)

tree = ast.parse(
    fixture_path.read_text(encoding="utf-8-sig")
)

nodes = []

for node in tree.body:

    if isinstance(node, ast.Import):
        if not any(a.name == "pytest" for a in node.names):
            nodes.append(node)

    elif isinstance(node, ast.ImportFrom):
        if node.module != "pytest":
            nodes.append(node)

    elif isinstance(node, ast.Assign):
        if any(
            isinstance(t, ast.Name)
            and t.id == "STANDARD_CARD_COSTS"
            for t in node.targets
        ):
            nodes.append(node)

    elif isinstance(node, ast.FunctionDef):
        if node.name in {
            "_towers",
            "_ability_entity",
            "_observation"
        }:
            nodes.append(node)

namespace = {}

exec(
    compile(
        ast.Module(body=nodes, type_ignores=[]),
        str(fixture_path),
        "exec"
    ),
    namespace
)

make_observation = namespace["_observation"]

checkpoint = (
    upstream / "checkpoints" / "General"
    / "checkpoint-step-00000460.pt"
)

expected_sha256 = (
    "2fb7a94fa5df0f12bd72433874487bc7d"
    "84a4efb2a6dac827d7adff0a5eef083"
)

with checkpoint.open("rb") as stream:
    digest = hashlib.file_digest(
        stream, "sha256"
    ).hexdigest()

if digest != expected_sha256:
    raise RuntimeError("Checkpoint SHA256 mismatch")

loaded = load_policy_v4(
    checkpoint,
    device="cuda"
)

bundle = production_semantic_bundle()

roles = {
    card: (False, False)
    for card in STANDARD_DECK
}

roles[STANDARD_DECK[0]] = (True, False)
roles[STANDARD_DECK[1]] = (False, True)

results = []

for count in [0, 3, 15]:

    for forced in [False]:

        observation = replace(
            make_observation(skeleton_count=count),
            tick=90
        )

        tensorizer = UniversalObservationTensorizerV4(
            actor_owner=0,
            card_catalog=bundle.card_catalog,
            ability_catalog=bundle.ability_catalog,
            entity_archetype_catalog=bundle.entity_archetype_catalog,
            effect_catalog=bundle.effect_catalog,
            card_specs=bundle.card_specs,
            deck=STANDARD_DECK,
            tracker=None,
            deck_roles=roles
        )

        session = PolicySessionV4(
            loaded.model,
            tensorizer,
            device="cuda",
            sample=False,
            validate_tensors=True
        )

        session.start_episode(
            observation,
            initial_elixir={0: 10.0, 1: 10.0}
        )

        try:
            torch.cuda.synchronize()
            started = time.perf_counter()

            decision = session.decide(
                observation,
                force_act=forced
            )

            torch.cuda.synchronize()

            result = {
                "scenario": f"skeleton_fixture_{count}",
                "forced_test": forced,
                "inference_ms": decision.inference_ms,
                "total_ms": (
                    time.perf_counter() - started
                ) * 1000,
                "actions": [
                    a.to_dict()
                    for a in decision.decoded.actions
                ],
                "recurrent_state_finite": bool(
                    torch.isfinite(
                        session.state.hidden
                    ).all().item()
                    and torch.isfinite(
                        session.state.cell
                    ).all().item()
                ),
                "actions_executed": 0
            }

            results.append(result)

            print(
                json.dumps(result, indent=2),
                flush=True
            )

        finally:
            session.end_episode()

report = {
    "version": "Normal Structured Policy Decision Test",
    "model": "General",
    "checkpoint_sha256": digest,
    "source": "synthetic_upstream_observation_fixture",
    "gpu": torch.cuda.get_device_name(0),
    "tests_completed": len(results),
    "results": results,
    "playing_strength_verified": False,
    "real_replay_verified": False,
    "closed_loop_verified": False,
    "live_game_connected": False,
    "actions_executed": 0
}

path = root / "reports" / "structured-policy-normal.json"

path.write_text(
    json.dumps(report, indent=2, allow_nan=False),
    encoding="utf-8"
)

print("\n=== STRUCTURED POLICY TEST COMPLETE ===")
print("Tests:", len(results))
print("Report:", path)

