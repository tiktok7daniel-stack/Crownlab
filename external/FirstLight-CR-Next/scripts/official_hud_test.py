import os
import sys
import json
import time
import shutil
import traceback
from pathlib import Path
from dataclasses import asdict

root = Path(__file__).resolve().parents[1]
source = Path(r"C:\AI\CR-Vision")
run_id = str(time.time_ns())

runtime = root / "runtime" / "hud-v3" / run_id
package = runtime / "cr_bot"
output = root / "reports" / "official-hud" / run_id

output.mkdir(parents=True, exist_ok=True)

models = root / "models" / "vision"
templates = runtime / "templates"

print("=== PREPARING HUD RUNTIME ===", flush=True)

modules = [
    "domain/constants.py",
    "domain/rois.py",
    "vision/model_loader.py",
    "vision/image_utils.py",
    "vision/elixir.py",
    "vision/timer.py",
    "vision/tower_hp_ocr.py",
    "vision/roi_adapt.py"
]

for module in modules:
    src = source / "src" / "cr_bot" / module
    dst = package / module

    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)

    print("[COPIED]", module, flush=True)

for folder in [package, package/"domain", package/"vision"]:
    (folder/"__init__.py").touch()

required = [
    f"elixir_{i}.png" for i in range(11)
]

for directory in ["numbers", "expert_numbers"]:
    required.extend(
        f"{directory}/{i}.png" for i in range(10)
    )
    required.append(f"{directory}/semi_colon.png")

candidates = [
    p.parent
    for p in (source / "assets").rglob("elixir_0.png")
    if all((p.parent / name).is_file() for name in required)
]

if len(candidates) != 1:
    raise RuntimeError(
        f"Expected one complete template directory: {candidates}"
    )

for name in required:
    dst = templates / name
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(candidates[0] / name, dst)

(package / "paths.py").write_text(
    "from pathlib import Path\n"
    + f"MODELS_DIR = Path({str(models)!r})\n"
    + f"TEMPLATES_DIR = Path({str(templates)!r})\n",
    encoding="utf-8"
)

sys.path.insert(0, str(runtime))

os.environ["CARD_CLASSIFIER_DEVICE"] = "cuda"
os.environ["TOWER_HP_OCR_DEVICE"] = "cuda"

import cv2
import torch

if not torch.cuda.is_available():
    raise RuntimeError("CUDA unavailable")

print("GPU:", torch.cuda.get_device_name(0))

from cr_bot.vision import model_loader

def safe_load(path, device):
    return torch.load(
        path,
        map_location=device,
        weights_only=True
    )

model_loader.load_torch_checkpoint = safe_load

from cr_bot.domain.rois import ROIS

components = {}
errors = {}

def initialize(name, loader):
    try:
        components[name] = loader()
        print("[READY]", name, flush=True)
    except Exception as exc:
        errors[name] = str(exc)
        traceback.print_exc()

def load_cards():
    from cr_bot.vision import image_utils

    for name in [
        "hand_classifier_best.pt",
        "next_classifier_best.pt"
    ]:
        model = model_loader.load_card_classifier(models / name)

        if model is None:
            raise RuntimeError(f"Missing model: {name}")

        if next(model.model.parameters()).device.type != "cuda":
            raise RuntimeError(f"Model not on GPU: {name}")

        print(
            name,
            "| Classes:", len(model.classes),
            "| Device:", model.device,
            flush=True
        )

    return image_utils

def load_hp():
    from cr_bot.vision.tower_hp_ocr import TowerHPOCR

    return TowerHPOCR(
        models / "tower_hp_crnn_best.pt",
        device="cuda"
    )

def load_elixir():
    from cr_bot.vision.elixir import extract_elixir
    return extract_elixir

def load_timer():
    from cr_bot.vision.timer import extract_time
    return extract_time

initialize("cards", load_cards)
initialize("tower_hp", load_hp)
initialize("elixir", load_elixir)
initialize("timer", load_timer)

video = Path(r"C:\Users\tikto\Videos\Screen Recordings\cr.mp4")

# Reference values manually read from supplied preview images.
# None means empty/transitioning slot or unavailable reference.
references = {450: {'timer': None, 'elixir': 5, 'hand': ['arrows', 'knight', 'archers', 'minions'], 'next': 'fireball', 'enemy_left_hp': 560, 'own_left_hp': 1400, 'own_right_hp': 1400}, 600: {'timer': None, 'elixir': 6, 'hand': ['arrows', 'knight', 'archers', 'minions'], 'next': 'fireball', 'enemy_left_hp': 560, 'own_left_hp': 1400, 'own_right_hp': 1281}, 750: {'timer': None, 'elixir': 8, 'hand': ['arrows', 'knight', 'archers', 'minions'], 'next': 'fireball', 'enemy_left_hp': 560, 'own_left_hp': 1400, 'own_right_hp': 1281}, 900: {'timer': None, 'elixir': 10, 'hand': ['arrows', 'knight', 'archers', 'minions'], 'next': 'fireball', 'enemy_left_hp': 560, 'own_left_hp': 1400, 'own_right_hp': 1281}, 1350: {'timer': None, 'elixir': 3, 'hand': ['arrows', 'giant', 'fireball', 'musketeer'], 'next': 'mini-pekka', 'enemy_left_hp': 560, 'enemy_king_hp': 960}, 1500: {'timer': None, 'elixir': 1, 'hand': ['arrows', 'giant', 'mini-pekka', 'musketeer'], 'next': None, 'enemy_left_hp': 560, 'enemy_king_hp': 918}, 1650: {'timer': None, 'elixir': 3, 'hand': ['arrows', 'giant', 'mini-pekka', 'musketeer'], 'next': 'archers', 'enemy_left_hp': 485, 'enemy_king_hp': 623}}

def crop(frame, key):
    x, y, w, h = ROIS[key]
    return frame[y:y+h, x:x+w].copy()

tower_keys = {
    "enemy_king": "opponent_king_health_text",
    "own_king": "player_king_health_text",
    "enemy_support_left": "opponent_left_support_health_text",
    "enemy_support_right": "opponent_right_support_health_text",
    "own_support_left": "player_left_support_health_text",
    "own_support_right": "player_right_support_health_text"
}

def analyze(frame, index):
    frame = cv2.resize(frame, (1080, 2400))
    ref = references[index]

    result = {
        "frame": index,
        "reference": ref,
        "predictions": {},
        "errors": {}
    }

    predictions = result["predictions"]
    started = time.perf_counter()

    if "cards" in components:
        try:
            utils = components["cards"]

            slots = [
                crop(frame, f"hand_card_slot_{i}")
                for i in range(1, 5)
            ]

            predictions["hand"] = (
                utils.classify_hand_card_slots(slots)
            )

            predictions["next"] = (
                utils.classify_card_for_slot(
                    crop(frame, "next_card_slot"),
                    {},
                    {},
                    "next_card"
                )
            )

            for i, image in enumerate(slots, 1):
                cv2.imwrite(
                    str(output / f"{index}_card_{i}.jpg"),
                    image
                )

        except Exception as exc:
            result["errors"]["cards"] = str(exc)

    if "tower_hp" in components:
        try:
            crops = {
                name: crop(frame, key)
                for name, key in tower_keys.items()
            }

            hp = components["tower_hp"].predict_batch(crops)

            predictions["tower_hp"] = {
                name: asdict(value)
                for name, value in hp.items()
            }

            for name, image in crops.items():
                cv2.imwrite(
                    str(output / f"{index}_{name}.jpg"),
                    image
                )

        except Exception as exc:
            result["errors"]["tower_hp"] = str(exc)

    if "elixir" in components:
        try:
            elixir = components["elixir"](frame)

            predictions["elixir"] = {
                "digit": int(elixir["displayed_digit"]),
                "estimated_total": float(
                    elixir["displayed_digit"]
                    + elixir["estimated_value"]
                )
            }

        except Exception as exc:
            result["errors"]["elixir"] = str(exc)

    if "timer" in components:
        try:
            predictions["timer"] = (
                components["timer"](frame)
            )
        except Exception as exc:
            result["errors"]["timer"] = str(exc)

    torch.cuda.synchronize()

    result["processing_ms"] = (
        time.perf_counter() - started
    ) * 1000

    cv2.imwrite(
        str(output / f"{index}_original.jpg"),
        frame
    )

    return result

cap = cv2.VideoCapture(str(video))

if not cap.isOpened():
    raise RuntimeError("Cannot open recorded video")

records = []

try:
    for index in range(max(references) + 1):
        if index not in references:
            if not cap.grab():
                break
            continue

        ok, frame = cap.read()

        if not ok:
            break

        result = analyze(frame, index)
        records.append(result)

        print(
            json.dumps(result, indent=2),
            flush=True
        )
finally:
    cap.release()

report = {
    "version": "Official Clash Royale HUD diagnostic",
    "gpu": torch.cuda.get_device_name(0),
    "initialized_components": list(components),
    "initialization_errors": errors,
    "frames_processed": len(records),
    "frames_expected": len(references),
    "accuracy_verified": False,
    "policy_ready": False,
    "live_game_connected": False,
    "frames": records
}

path = output / "hud-report.json"

path.write_text(
    json.dumps(report, indent=2),
    encoding="utf-8"
)

print("\n=== HUD DIAGNOSTIC COMPLETE ===")
print("Components:", len(components), "/ 4")
print("Frames:", len(records), "/", len(references))
print("Report:", path)

if (
    errors
    or len(records) != len(references)
    or any(r["errors"] for r in records)
):
    sys.exit(1)
