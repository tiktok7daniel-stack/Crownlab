"""Adaptive HUD candidate review on recorded files only; preserve uncertainty."""
from __future__ import annotations
import argparse
from dataclasses import asdict
import hashlib
import json
import math
import os
from pathlib import Path
import statistics
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from integration.hud_candidates import reconcile_card, review_sequence, scaled_hud_roi
HP_KEYS = {
    "enemy_king": "opponent_king_health_text",
    "enemy_support_left": "opponent_left_support_health_text",
    "enemy_support_right": "opponent_right_support_health_text",
    "own_king": "player_king_health_text",
    "own_support_left": "player_left_support_health_text",
    "own_support_right": "player_right_support_health_text",
}


def hp_anchor_rois(detections, width, height):
    """Use detected health-bar rectangles, not fixed text locations.

    Geometric labels and OCR crops are candidates, not verified identities.
    Reject competing, substantially separated bars for one slot.
    """
    candidates = {}
    for d in detections:
        if d.get("class") not in {"tower-bar", "king-tower-bar", "dagger-duchess-tower-bar"}:
            continue
        confidence = float(d.get("confidence", 0))
        if not math.isfinite(confidence) or not 0.65 <= confidence <= 1.0:
            continue
        x0,y0,x1,y1 = map(float,d["bbox"])
        if not (0 <= x0 < x1 <= width and 0 <= y0 < y1 <= height):
            continue
        cx,cy = (x0+x1)/2/width,(y0+y1)/2/height
        if not (0.035 <= cy <= 0.82) or abs(cy-.46)<.10:
            continue
        bw,bh = x1-x0,y1-y0
        if not (.045*width <= bw <= .32*width and .005*height <= bh <= .06*height):
            continue
        side = "enemy" if cy < .46 else "own"
        if d["class"] == "king-tower-bar":
            if not .30 <= cx <= .70:
                continue
            key = side+"_king"
        else:
            if cx < .38:
                key = side+"_support_left"
            elif cx > .62:
                key = side+"_support_right"
            else:
                continue
        candidates.setdefault(key,[]).append((confidence, (x0,y0,x1,y1)))
    result = {}
    for key, rows in candidates.items():
        rows.sort(reverse=True)
        _,(x0,y0,x1,y1) = rows[0]
        if any(abs((a+c-x0-x1)/2) > .035*width or abs((b+d-y0-y1)/2) > .025*height
               for _,(a,b,c,d) in rows[1:]):
            continue
        bw,bh=x1-x0,y1-y0
        left=max(0,round(x0-.08*bw))
        top=max(0,round(y0-.12*bh))
        right=min(width,round(x1+.08*bw))
        bottom=min(height,round(y1+.15*bh))
        if right>left and bottom>top:
            result[key]=(left,top,right-left,bottom-top)
    return result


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
    p.add_argument("--active-range", nargs=2, type=float, metavar=("START", "END"),
                   help="Independently reviewed battle interval in video seconds")
    p.add_argument("--timer-at-start", type=int,
                   help="Visible countdown seconds at START, within one continuous countdown phase")
    a = p.parse_args()
    if a.active_range and (not all(math.isfinite(t) for t in a.active_range)
                           or not 0 <= a.active_range[0] < a.active_range[1]):
        p.error("--active-range must be finite and increasing")
    if a.timer_at_start is not None and (not a.active_range or not 1 <= a.timer_at_start <= 359):
        p.error("--timer-at-start requires --active-range and 1 to 359 countdown seconds")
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
    from cr_bot.vision.roi_adapt import adapt_rois_for_probe, resolve_crop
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

    def reference_crop(img, key):
        height, width = img.shape[:2]
        x, y, w, h = scaled_hud_roi(ROIS[key], width, height)
        return img[y:y+h, x:x+w]

    out = ROOT/"reports"/"adaptive-hud"/str(time.time_ns())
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
        last_probe = -math.inf
        entries = {}
        warnings = []
        probe_size = None
        probe_count = 0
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
            height,width = native.shape[:2]
            if (width,height) != probe_size or record["time_seconds"]-last_probe >= 5 or target in preview_indices:
                found, _, warnings, size = adapt_rois_for_probe(native, draw_overlay=False)
                if tuple(size) != (width,height):
                    raise RuntimeError("Probe dimensions differ")
                entries = {e["name"]: e for e in found}
                probe_size = (width,height)
                last_probe = record["time_seconds"]
                probe_count += 1
            rois = {k:e["rect"] for k,e in entries.items()}
            hand = [card(v) for v in image_utils.classify_hand_card_slots(
                [resolve_crop(native,k,rois=rois) for k in slots])]
            nxt = card(image_utils.classify_card_for_slot(resolve_crop(native,"next_card_slot",rois=rois),{},{},"next_card"))
            reference_hand = [card(v) for v in image_utils.classify_hand_card_slots(
                [reference_crop(native, k) for k in slots])]
            reference_next = card(image_utils.classify_card_for_slot(
                reference_crop(native, "next_card_slot"), {}, {}, "next_card"))
            hand = [reconcile_card(candidate, ref) for candidate, ref in zip(hand, reference_hand, strict=True)]
            nxt = reconcile_card(nxt, reference_next)
            elixir = extract_elixir(native,rois=rois)
            digit = float(elixir["displayed_digit"])
            fraction = float(elixir["estimated_value"])
            elixir = {"displayed_digit": digit if math.isfinite(digit) else None,
                      "estimated_value": fraction if math.isfinite(fraction) else None}
            timer = str(extract_time(native,rois=rois))
            hp_rects = hp_anchor_rois(record["detections"],width,height)
            hp = {k: {"value": None, "text": "", "rejected_reason": "no_unambiguous_bar_anchor"}
                  for k in HP_KEYS}
            hp.update({k:asdict(v) for k,v in ocr.predict_batch({
                k:native[y:y+h,x:x+w] for k,(x,y,w,h) in hp_rects.items()
            }).items()})
            torch.cuda.synchronize()
            ms = (time.perf_counter()-tick)*1000
            results.append({**record, "hud_processing_ms":ms,
                            "hand_candidates":hand,"next_candidate":nxt,
                            "elixir_candidate":elixir,
                            "timer_raw":timer,"tower_hp_candidates":hp,
                            "roi_sources":{k:e["source"] for k,e in entries.items()},
                            "roi_probe_time_seconds":last_probe,"roi_warnings":warnings,
                            "hp_anchor_rois":hp_rects,
                            "hud_layout_verified":False,"policy_ready":False})
            if target in preview_indices:
                overlay = native.copy()
                for key in preview_keys:
                    if key in HP_KEYS.values():
                        continue
                    x,y,w,h = rois[key]
                    color = (0,255,0) if entries[key]["source"]=="landmark" else (0,255,255)
                    cv2.rectangle(overlay,(x,y),(x+w,y+h),color,3)
                    cv2.putText(overlay,key,(x,max(20,y-5)),cv2.FONT_HERSHEY_SIMPLEX,.55,color,2)
                for key,(x,y,w,h) in hp_rects.items():
                    cv2.rectangle(overlay,(x,y),(x+w,y+h),(255,255,0),3)
                    cv2.putText(overlay,key,(x,max(20,y-5)),cv2.FONT_HERSHEY_SIMPLEX,.55,(255,255,0),2)
                cv2.putText(overlay,f"Frame {target} / {record['time_seconds']:.1f}s",
                            (20,40),cv2.FONT_HERSHEY_SIMPLEX,.9,(255,255,255),2)
                panels.append(cv2.resize(overlay,(432,960),interpolation=cv2.INTER_AREA))
            if len(results)%50==0:
                print(f"[HUD] {len(results)}/{len(frames)}",flush=True)
    finally:
        cap.release()
    elapsed = time.perf_counter()-started
    review_sequence(results, active_range=a.active_range, timer_at_start=a.timer_at_start)
    warm = [r["hud_processing_ms"] for r in results[1:]] or [results[0]["hud_processing_ms"]]
    report = {"version":"Adaptive Recorded HUD Review V3","source":str(video),
              "source_sha256":dense["source_sha256"],"dense_source_sha256":hashlib.sha256(raw).hexdigest(),
              "hud_runtime":str(runtime),"frames_processed":len(results),
              "sample_fps":dense["sample_fps"],"hud_roi_profile":"native landmark candidates with scaled fallback; provisional",
              "reviewed_active_range":a.active_range, "reviewed_timer_at_start":a.timer_at_start,
              "probe_count":probe_count,"hp_anchor_frames":sum(bool(r["hp_anchor_rois"]) for r in results),
              "hp_candidate_counts":{k:sum(r["tower_hp_candidates"][k]["value"] is not None for r in results) for k in HP_KEYS},
              "frames_with_four_high_confidence_cards":sum(all(c["passes_confidence_filter"] for c in r["hand_candidates"]) for r in results),
              "frames_with_timer_candidate":sum(r["timer_candidate"] is not None for r in results),
              "frames_with_next_candidate":sum(r["next_candidate"]["passes_confidence_filter"] for r in results),
              "hud_warm_mean_ms":statistics.mean(warm),"hud_warm_p95_ms":sorted(warm)[math.ceil(.95*len(warm))-1],
              "elapsed_seconds":elapsed,"hud_layout_verified":False,"accuracy_verified":False,
              "track_accuracy_verified":False,"arena_coordinates_verified":False,"policy_ready":False,
              "live_game_connected":False,"actions_executed":0,"frames":results}
    (out/"adaptive-hud.json").write_text(json.dumps(report,indent=2,allow_nan=False),encoding="utf-8")
    if panels:
        while len(panels)%3:
            panels.append(np.zeros_like(panels[0]))
        sheet=np.vstack([np.hstack(panels[i:i+3]) for i in range(0,len(panels),3)])
        if not cv2.imwrite(str(out/"adaptive-layout.jpg"),sheet):
            raise RuntimeError("Could not write HUD layout review")
    print("ADAPTIVE HUD REVIEW COMPLETE")
    print(json.dumps({k:v for k,v in report.items() if k!="frames"},indent=2))
    print("Report:",out)


if __name__=="__main__":
    main()
