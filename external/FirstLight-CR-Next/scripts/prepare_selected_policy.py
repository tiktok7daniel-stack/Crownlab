"""Prepare the exact UI-selected FirstLight policy and deck locally.

No device transport, observations from an online match, or action dispatch.
The process owns a loaded policy until stopped; no episode is started.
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

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = ROOT / "upstream" / "firstlight"
PIN = "4c82496ad5af49a3c7ea2392f26ff7bac33d9707"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", required=True, type=Path)
    args = parser.parse_args()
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
    sys.path.insert(0,str(UPSTREAM))
    import torch
    from native_runner.training.v4.factory import production_semantic_bundle, deck_roles_from_form_availability
    from native_runner.training.v4.tensorizer import UniversalObservationTensorizerV4
    from native_runner.training.v4.policy_session import load_policy_v4, PolicySessionV4
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is unavailable; no silent CPU fallback")
    device = "cuda:0"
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
    policy = PolicySessionV4(loaded.model,tensorizer,device=device,sample=False)
    torch.cuda.synchronize()
    report = {"version":"Prepared Local Policy V1","selection":str(session_path),
              "model_sha256":digest,"checkpoint_id":loaded.checkpoint_id,
              "training_stage":loaded.training_stage,"deck":list(tensorizer.deck),
              "forms":forms,"card_data":"15.535","gpu":torch.cuda.get_device_name(0),
              "load_seconds":time.perf_counter()-started,
              "model_loaded":True,"deck_tensorizer_prepared":True,
              "tower_troop_selected":data["tower_troop_id"],
              "episode_started":False,"inference_executed":False,
              "live_game_connected":False,"game_inputs_enabled":False}
    out=ROOT/"reports"/"policy-runtime"/str(time.time_ns())
    out.mkdir(parents=True,exist_ok=False)
    (out/"ready.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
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
