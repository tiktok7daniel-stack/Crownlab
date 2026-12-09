"""Join existing recorded detections to HUD candidates at the exact source frame indices."""
from __future__ import annotations
import argparse
from dataclasses import asdict
import hashlib
import json
import math
import os
from pathlib import Path
import re
import statistics
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
HP_KEYS = {
    "enemy_king": "opponent_king_health_text",
    "enemy_support_left": "opponent_left_support_health_text",
    "enemy_support_right": "opponent_right_support_health_text",
    "own_king": "player_king_health_text",
    "own_support_left": "player_left_support_health_text",
    "own_support_right": "player_right_support_health_text",
}


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def card(value):
    name, confidence = value
    confidence = None if confidence is None else float(confidence)
    if confidence is not None and not math.isfinite(confidence):
        confidence = None
    return {"name": name, "confidence": confidence,
            "passes_confidence_filter": bool(name and confidence is not None and confidence >= 80)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dense", type=Path, required=True)
    p.add_argument("--hud-runtime", type=Path, required=True)
    a = p.parse_args()
    runtime = a.hud_runtime.resolve(strict=True)
    if not (runtime/"cr_bot"/"vision"/"image_utils.py").is_file():
        raise ValueError("Expected the existing isolated HUD runtime directory")
    sys.path.insert(0, str(runtime))
    os.environ["CARD_CLASSIFIER_DEVICE"] = "cuda"
    os.environ["TOWER_HP_OCR_DEVICE"] = "cuda"
    import cv2
    import numpy as np
    import torch
    from cr_bot.vision import model_loader
    model_loader.load_torch_checkpoint = lambda path, device: torch.load(
        Path(path), map_location=device, weights_only=True)
    from cr_bot.domain.rois import ROIS
    from cr_bot.vision import image_utils
    from cr_bot.vision.elixir import extract_elixir
    from cr_bot.vision.timer import extract_time
    from cr_bot.vision.tower_hp_ocr import get_tower_hp_ocr

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA unavailable")
    for path in (image_utils.HAND_CLASSIFIER_PATH, image_utils.NEXT_CLASSIFIER_PATH):
        loaded = model_loader.load_card_classifier(path)
        if loaded is None or loaded.device.type != "cuda":
            raise RuntimeError(f"Card classifier unavailable: {path}")
    ocr = get_tower_hp_ocr()
    if ocr.device.type != "cuda":
        raise RuntimeError("HP model not on CUDA")
    raw = a.dense.read_bytes()
    dense = json.loads(raw.decode("utf-8-sig"))
    if dense.get("version") != "Dense Recorded Vision Review V1" or dense.get("live_game_connected") is not False:
        raise ValueError("Expected a recorded dense review")
    video = Path(dense["source"]).resolve(strict=True)
    if sha(video) != dense["source_sha256"]:
        raise ValueError("Original video hash differs")
    frames = dense["frames"]
    indices = [f["frame"] for f in frames]
    if not indices or any(type(i) is not int or i < 0 for i in indices) or indices != sorted(set(indices)):
        raise ValueError("Invalid source indices")
    if len(frames) != dense["frames_processed"]:
        raise ValueError("Frame count differs")

    def crop(img, key):
        x,y,w,h = ROIS[key]
        return img[max(y,0):min(y+h,img.shape[0]),max(x,0):min(x+w,img.shape[1])]

    out = ROOT/"reports"/"fused-match"/str(time.time_ns())
    out.mkdir(parents=True, exist_ok=False)
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        raise RuntimeError("Cannot open source recording")
    results = []
    panels = []
    slots = [f"hand_card_slot_{i}" for i in range(1,5)]
    preview_keys = slots + ["next_card_slot","elixir_digit","elixir_bar","match_timer"] + list(HP_KEYS.values())
    preview_indices = {indices[round((len(indices)-1)*i/5)] for i in range(6)}
    started = time.perf_counter()
    try:
        fps = float(cap.get(cv2.CAP_PROP_FPS))
        dims = [int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))]
        if dims != dense["resolution"] or not math.isclose(fps, dense["source_fps"], rel_tol=1e-5):
            raise ValueError("Video metadata differs")
        current = -1
        for record in frames:
            target = record["frame"]
            if abs(target/fps - record["time_seconds"]) > 0.001:
                raise ValueError("Timestamp differs")
            while current < target:
                ok, native = cap.read()
                if not ok:
                    raise RuntimeError(f"Video ended before source frame {target}")
                current += 1
            tick = time.perf_counter()
            img = cv2.resize(native,(1080,2400),interpolation=cv2.INTER_AREA)
            hand = [card(v) for v in image_utils.classify_hand_card_slots([crop(img,k) for k in slots])]
            nxt = card(image_utils.classify_card_for_slot(crop(img,"next_card_slot"),{},{},"next_card"))
            elixir = extract_elixir(img)
            digit = float(elixir["displayed_digit"])
            fraction = float(elixir["estimated_value"])
            elixir = {"displayed_digit": digit if math.isfinite(digit) else None,
                      "estimated_value": fraction if math.isfinite(fraction) else None}
            timer = str(extract_time(img))
            valid_timer = bool(re.fullmatch(r"[0-3]:[0-5][0-9]", timer))
            hp = {k: asdict(v) for k,v in ocr.predict_batch({k:crop(img,r) for k,r in HP_KEYS.items()}).items()}
            torch.cuda.synchronize()
            ms = (time.perf_counter()-tick)*1000
            results.append({**record, "hud_processing_ms":ms,
                            "hand_candidates":hand,"next_candidate":nxt,
                            "elixir_candidate":elixir,"timer_candidate":timer if valid_timer else None,
                            "timer_raw":timer,"tower_hp_candidates":hp,
                            "hud_layout_verified":False,"policy_ready":False})
            if target in preview_indices:
                overlay = img.copy()
                for key in preview_keys:
                    x,y,w,h = ROIS[key]
                    cv2.rectangle(overlay,(x,y),(x+w,y+h),(0,255,255),3)
                    cv2.putText(overlay,key.replace("opponent_","e_").replace("player_","o_"),
                                (x,max(20,y-5)),cv2.FONT_HERSHEY_SIMPLEX,.45,(0,255,255),1)
                cv2.putText(overlay,f"Frame {target} / {record['time_seconds']:.1f}s",
                            (20,40),cv2.FONT_HERSHEY_SIMPLEX,.9,(255,255,255),2)
                panels.append(cv2.resize(overlay,(432,960),interpolation=cv2.INTER_AREA))
            if len(results)%50==0:
                print(f"[HUD] {len(results)}/{len(frames)}",flush=True)
    finally:
        cap.release()
    elapsed = time.perf_counter()-started
    warm = [r["hud_processing_ms"] for r in results[1:]] or [results[0]["hud_processing_ms"]]
    report = {"version":"Fused Recorded Match Review V1","source":str(video),
              "source_sha256":dense["source_sha256"],"dense_source_sha256":hashlib.sha256(raw).hexdigest(),
              "hud_runtime":str(runtime),"frames_processed":len(results),
              "sample_fps":dense["sample_fps"],"hud_roi_profile":"legacy 1080x2400 normalized; provisional",
              "frames_with_four_high_confidence_cards":sum(all(c["passes_confidence_filter"] for c in r["hand_candidates"]) for r in results),
              "frames_with_timer_candidate":sum(r["timer_candidate"] is not None for r in results),
              "frames_with_next_candidate":sum(r["next_candidate"]["passes_confidence_filter"] for r in results),
              "hud_warm_mean_ms":statistics.mean(warm),"hud_warm_p95_ms":sorted(warm)[math.ceil(.95*len(warm))-1],
              "elapsed_seconds":elapsed,"hud_layout_verified":False,"accuracy_verified":False,
              "track_accuracy_verified":False,"arena_coordinates_verified":False,"policy_ready":False,
              "live_game_connected":False,"actions_executed":0,"frames":results}
    (out/"fused-match.json").write_text(json.dumps(report,indent=2,allow_nan=False),encoding="utf-8")
    if panels:
        while len(panels)%3:
            panels.append(np.zeros_like(panels[0]))
        sheet=np.vstack([np.hstack(panels[i:i+3]) for i in range(0,len(panels),3)])
        if not cv2.imwrite(str(out/"hud-layout.jpg"),sheet):
            raise RuntimeError("Could not write HUD layout review")
    print("FUSED MATCH REVIEW COMPLETE")
    print(json.dumps({k:v for k,v in report.items() if k!="frames"},indent=2))
    print("Report:",out)


if __name__=="__main__":
    main()
