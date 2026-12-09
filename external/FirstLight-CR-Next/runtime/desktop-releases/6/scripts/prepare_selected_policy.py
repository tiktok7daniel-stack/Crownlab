"""Prepare the exact UI-selected FirstLight policy and deck locally.

No device transport, observations from an online match, or action dispatch.
The process owns a loaded policy until stopped. Optional validation uses synthetic observations or an annotated offline replay.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

CODE_ROOT = Path(__file__).resolve().parents[1]
ROOT = Path(os.environ.get("FIRSTLIGHT_PROJECT_ROOT", CODE_ROOT)).resolve()
UPSTREAM = ROOT / "upstream" / "firstlight"
PIN = "4c82496ad5af49a3c7ea2392f26ff7bac33d9707"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", required=True, type=Path)
    checks = parser.add_mutually_exclusive_group()
    checks.add_argument("--check-unknown-opponent", action="store_true",
                        help="Run synthetic FAIR observation checks before reporting ready")
    checks.add_argument("--annotated-replay", type=Path,
                        help="Run inference on an independently annotated offline FAIR replay")
    parser.add_argument("--device", choices=("cuda:0", "cpu"), default="cuda:0",
                        help="CPU is available for explicit offline validation")
    args = parser.parse_args()
    replay_path = args.annotated_replay.resolve(strict=True) if args.annotated_replay else None
    validating = args.check_unknown_opponent or replay_path is not None
    if args.device == "cpu" and not validating:
        parser.error("--device cpu requires --check-unknown-opponent or --annotated-replay")
    session_path = args.session.resolve(strict=True)
    data = json.loads(session_path.read_text(encoding="utf-8-sig"))
    if (data.get("version"), data.get("runtime_profile"), data.get("card_data")) != (
        "FirstLight Session Selection V1", "firstlight-original", "15.535"):
        raise ValueError("Unsupported session profile")
    if data.get("game_inputs_enabled") is not False:
        raise ValueError("Only input-disabled sessions are supported")
    deck, forms = data["deck"], data["forms"]
    if len(deck) != 8 or len(set(deck)) != 8 or any(type(x) is not int for x in deck):
        raise ValueError("Expected eight unique card IDs")
    if len(forms) != 8 or any(type(x) is not int or x not in (0,1,2) for x in forms):
        raise ValueError("Invalid form masks")
    manifest = json.loads((UPSTREAM/"checkpoints/manifest.json").read_text(encoding="utf-8"))
    model = Path(data["model_path"]).resolve(strict=True)
    with model.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != data["model_sha256"] or not any(
        item["sha256"] == digest and item["bytes"] == model.stat().st_size
        and item["path"] == data["model_release_path"] for item in manifest["models"]):
        raise ValueError("Model hash or release path differs")
    if subprocess.check_output(["git","-C",str(UPSTREAM),"rev-parse","HEAD"],text=True).strip() != PIN:
        raise ValueError("Upstream revision differs")
    os.chdir(UPSTREAM)
    sys.path[:0] = [str(UPSTREAM), str(CODE_ROOT)]
    import torch
    from native_runner.training.v4.factory import production_semantic_bundle, deck_roles_from_form_availability
    from native_runner.training.v4.tensorizer import UniversalObservationTensorizerV4
    from native_runner.training.v4.policy_session import load_policy_v4, PolicySessionV4
    if args.device == "cuda:0" and not torch.cuda.is_available():
        raise RuntimeError("CUDA is unavailable; no silent CPU fallback")
    device = args.device
    started = time.perf_counter()
    bundle = production_semantic_bundle()
    tensorizer = UniversalObservationTensorizerV4(
        actor_owner=0, card_catalog=bundle.card_catalog,
        ability_catalog=bundle.ability_catalog, entity_archetype_catalog=bundle.entity_archetype_catalog,
        effect_catalog=bundle.effect_catalog, card_specs=bundle.card_specs,
        deck=deck, deck_roles=deck_roles_from_form_availability(deck, forms),
        reject_unknown_public_semantics=True)
    loaded = load_policy_v4(model,device=device)
    if loaded.checkpoint_sha256 != digest:
        raise RuntimeError("Loaded checkpoint hash differs")
    policy = PolicySessionV4(
        loaded.model, tensorizer, device=device, sample=False,
        validate_tensors=validating,
    )
    if device == "cuda:0":
        torch.cuda.synchronize()
    load_seconds = time.perf_counter() - started
    report = {"version":"Prepared Local Policy V1","selection":str(session_path),
              "model_sha256":digest,"checkpoint_id":loaded.checkpoint_id,
              "training_stage":loaded.training_stage,"deck":list(tensorizer.deck),
              "forms":forms,"card_data":"15.535","device":device,
              "gpu":torch.cuda.get_device_name(0) if device == "cuda:0" else None,
              "load_seconds":load_seconds,
              "model_loaded":True,"deck_tensorizer_prepared":True,
              "tower_troop_selected":data["tower_troop_id"],
              "episode_started":False,"inference_executed":False,
              "live_game_connected":False,"game_inputs_enabled":False}
    if args.check_unknown_opponent:
        from check_unknown_opponent import check_unknown_opponent
        report["unknown_opponent_check"] = check_unknown_opponent(policy, data["tower_troop_id"])
        report["inference_executed"] = True
    if replay_path is not None:
        from integration.selected_policy_replay import run_selected_replay
        report["annotated_replay_check"] = run_selected_replay(policy, replay_path, data["tower_troop_id"])
        report["inference_executed"] = True
    out=ROOT/"reports"/"policy-runtime"/str(time.time_ns())
    out.mkdir(parents=True,exist_ok=False)
    (out/"ready.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    if args.check_unknown_opponent:
        counts = report["unknown_opponent_check"]["known_opponent_card_counts"]
        print("UNKNOWN OPPONENT CHECK PASSED " + " -> ".join(f"{count}/8" for count in counts), flush=True)
    if replay_path is not None:
        replay_check = report["annotated_replay_check"]
        print(f'ANNOTATED REPLAY CHECK PASSED {replay_check["observations"]} observations, '
              f'{replay_check["decisions"]} decisions', flush=True)
    print("LOCAL POLICY READY",flush=True)
    print(json.dumps(report,indent=2),flush=True)
    print("Report:",out/"ready.json",flush=True)
    try:
        input("Model is loaded. Press Enter to release it (no game actions). ")
    except (EOFError,KeyboardInterrupt):
        pass
    finally:
        policy.end_episode()
    print("LOCAL POLICY STOPPED",flush=True)


if __name__=="__main__":
    main()
