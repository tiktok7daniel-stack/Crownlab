"""Read-only Clash-AI diagnostics for a USB phone, replay or saved screenshots."""
from __future__ import annotations

import argparse
from collections import Counter
from contextlib import nullcontext
from datetime import datetime
import json
from pathlib import Path
import queue
import subprocess
import sys
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import av
import cv2
import numpy as np

from clashai.analysis import Analysis, ROOT, load_profile, verify_models
from clashai.device import ADB, Device
from clashai.detect_yolo import Detector
from clashai.katacr_hud import KataHud
from clashai.neural import CrBotPolicy, HogRecognition, NeuralAnalysis, ReviewedTelemetry, validate_selection
from clashai.neural_telemetry import AutomaticTelemetry

ENGINE_NAMES = {"native": "Native Brain", "cr-bot": "CR-Bot PPO"}


def usb_devices():
    try:
        result = subprocess.run([ADB, "devices", "-l"], capture_output=True, text=True, check=True, timeout=5)
    except (OSError, subprocess.SubprocessError) as exc:
        raise RuntimeError(f"ADB failed. Check the scrcpy tools path: {exc}") from exc
    entries = {}
    for line in result.stdout.splitlines()[1:]:
        fields = line.split()
        if len(fields) >= 2 and fields[1] == "device" and ":" not in fields[0] and not fields[0].startswith("emulator"):
            model = next((f[6:] for f in fields[2:] if f.startswith("model:")), "Android")
            entries[f"{model} ({fields[0]})"] = fields[0]
    return entries


def live_frames(serial, resolution, interval, stop, update, duration):
    start = time.perf_counter()
    with Device(serial=serial, max_size=resolution, control=False) as dev:
        update(f"Connected · {dev.size[0]} × {dev.size[1]} · startup {time.perf_counter() - start:.2f} s")
        previous_frame = 0
        previous_time = start - interval
        linked = time.perf_counter()
        while not stop.is_set() and (duration is None or time.perf_counter() - linked < duration):
            if not dev.wait_frame(timeout=0.25, after=previous_frame):
                if not dev.alive:
                    raise RuntimeError("Device disconnected. Reconnect USB, unlock Android and restart analysis.")
                if time.perf_counter() - dev.frame()[1] > 2:
                    raise RuntimeError("Video is stale. Wake the phone and restart analysis.")
                continue
            img, received, number = dev.frame()
            previous_frame = number
            if received - previous_time >= interval:
                previous_time = received
                yield img, number, received - start, received


def offline_frames(source: Path, interval: float, limit: float | None, folder_fps: float, reviewed_frames=()):
    if source.is_dir():
        images = sorted(source.glob("*.png"))
        if not images:
            raise RuntimeError(f"No PNG frames in {source}")
        first_number = None
        for index, path in enumerate(images):
            suffix = path.stem.rsplit("_", 1)[-1]
            number = int(suffix) if suffix.isdecimal() else index
            first_number = number if first_number is None else first_number
            elapsed = (number - first_number) / folder_fps
            if limit is not None and elapsed >= limit:
                break
            img = cv2.imread(str(path))
            if img is None:
                raise RuntimeError(f"Cannot read frame: {path}")
            yield img, number, elapsed, None
        return

    with av.open(str(source)) as video:
        stream = video.streams.video[0]
        fps = float(stream.average_rate or 0)
        first_timestamp = None
        previous = -interval
        for number, frame in enumerate(video.decode(video=0)):
            timestamp = frame.time
            if timestamp is None:
                if fps <= 0:
                    raise RuntimeError("Replay has neither timestamps nor a valid frame rate")
                timestamp = number / fps
            first_timestamp = timestamp if first_timestamp is None else first_timestamp
            elapsed = timestamp - first_timestamp
            if limit is not None and elapsed >= limit:
                break
            if str(number) in reviewed_frames or elapsed - previous >= interval - 1e-8:
                previous = elapsed
                yield frame.to_ndarray(format="bgr24"), number, elapsed, None


def write_image(path, image):
    if not cv2.imwrite(str(path), image):
        raise OSError(f"Could not write {path}")


def save_frame(out, img, row, panels):
    number = row["frame"]
    stem = f"frame_{number:06}"
    write_image(out / f"{stem}.png", img)
    marked = img.copy()
    tiles = []
    for i, slot in enumerate(row["slots"], 1):
        x0, y0, x1, y1 = slot["box"]
        crop = img[y0:y1, x0:x1]
        if not crop.size:
            continue
        write_image(out / f"{stem}_slot{i}.png", crop)
        cv2.rectangle(marked, (x0, y0), (x1, y1), (0, 255, 255), 2)
        tile = cv2.copyMakeBorder(cv2.resize(crop, (108, 132)), 0, 30, 0, 0, cv2.BORDER_CONSTANT)
        score = slot["candidates"][0][1]
        cv2.putText(tile, slot["card"] or slot["status"], (2, 144), 0, 0.33, (255, 255, 255), 1)
        cv2.putText(tile, f"{score:.2f} m {slot['margin']:.2f}", (2, 158), 0, 0.33, (255, 255, 255), 1)
        tiles.append(tile)
    write_image(out / f"{stem}_rois.png", marked)
    if len(tiles) == 4:
        overview = cv2.resize(marked, (100, 220))
        strip = np.hstack(tiles)
        caption = np.zeros((58, strip.shape[1], 3), dtype=np.uint8)
        text = f"#{number} | elixir {row['elixir']} | {row['outcome']}"
        cv2.putText(caption, text, (6, 32), 0, 0.46, (255, 255, 255), 1)
        panels.append(np.hstack((overview, np.vstack((strip, caption)))))


def run(args, stop, update):
    validate_selection(args.engine, args.profile)
    runtime = getattr(args, "katacr_hud", None)
    if runtime and (args.engine != "cr-bot" or args.evidence is not None):
        raise RuntimeError("KataCR HUD requires automatic CR-Bot analysis")
    if getattr(args, "cr_bot_shadow", False) and (
        args.engine != "cr-bot" or args.evidence is not None or args.gui or args.source is None
    ):
        raise RuntimeError("CR-Bot shadow diagnostics require an offline source and automatic analysis")
    worker = KataHud(runtime, args.hud_device) if runtime else nullcontext()
    with worker as hud:
        run_session(args, stop, update, hud)


def run_session(args, stop, update, hud):
    out = args.out or ROOT / "runs" / f"readonly-{datetime.now():%Y%m%d-%H%M%S-%f}"
    out.mkdir(parents=True, exist_ok=True)
    metadata = dict(event="session", mode="read_only", deck_profile=args.profile,
                    source=str(args.source) if args.source else "USB", timestamp=datetime.now().isoformat(),
                    capture_max_size=args.resolution, folder_fps=args.folder_fps if args.source else None,
                    max_frame_age_ms=750, engine=args.engine)
    counts = Counter()
    panels = []
    update("Checking CUDA, model hashes and selected hand templates")
    metadata["gpu"] = verify_models()
    update(f"GPU ready · {metadata['gpu']}")
    neural = None
    interval = args.interval
    if args.engine == "cr-bot":
        telemetry = ReviewedTelemetry(args.evidence, args.source)
        update("Loading verified CR-Bot PPO checkpoint")
        policy = CrBotPolicy(args.policy_device)
        recognizer = HogRecognition()
        shadow = getattr(args, "cr_bot_shadow", False)
        automatic = (AutomaticTelemetry(hud, getattr(args, "opening_ocr", None), shadow=shadow)
                     if args.evidence is None else None)
        neural = NeuralAnalysis(policy, telemetry, recognizer, automatic)
        if automatic is not None:
            interval = policy.interval
        metadata.update(policy_load_ms=policy.load_ms, policy_device=str(policy.device),
                        observation_mode=("CR-Bot shadow diagnostic" if shadow else
                                          "automatic" if automatic is not None else "reviewed diagnostic"),
                        reviewed_frames=len(telemetry.frames), sample_interval_s=interval,
                        katacr_hud_device=args.hud_device if hud is not None else None)
        detector = Detector(weights=str(ROOT / "models/yolo/clashai_yolo11s.pt"), track=True, own_names=None,
                            observe_hud=automatic is not None)
        analyzer = Analysis(recognizer, neural=neural, detector=detector)
        update(f"CR-Bot PPO loaded · {policy.device} · {metadata['observation_mode']}")
    else:
        analyzer = Analysis(load_profile(args.profile))
    if stop.is_set():
        return
    if args.source:
        frames = offline_frames(args.source, interval, args.duration, args.folder_fps,
                                neural.telemetry.frames if neural else ())
    else:
        entries = usb_devices()
        serial = args.device or (next(iter(entries.values())) if len(entries) == 1 else None)
        if serial not in entries.values():
            raise RuntimeError("Select one authorized USB device. Check cable, debugging and the phone authorization prompt.")
        if neural is not None and neural.automatic is not None:
            update("Warming up automatic screen readers before live capture")
            started = time.perf_counter()
            neural.automatic.warmup(args.resolution)
            metadata["perception_warmup_ms"] = (time.perf_counter() - started) * 1000
        frames = live_frames(serial, args.resolution, interval, stop, update, args.duration)
    if neural is not None:
        import torch
        torch.cuda.reset_peak_memory_stats()
    wall_start, cpu_start = time.perf_counter(), time.process_time()
    with (out / "frames.jsonl").open("x", encoding="utf-8") as log:
        log.write(json.dumps(metadata) + "\n")
        end_state = "complete"
        try:
            for img, number, elapsed, received in frames:
                if stop.is_set():
                    break
                row = analyzer.process(img, number, elapsed, received)
                counts[row["outcome"]] += 1
                if args.save_images and (args.source or row["battle"]):
                    save_frame(out, img, row, panels)
                    if len(panels) == 8:
                        write_image(out / f"contact-through-{number:06}.png", np.vstack(panels))
                        panels.clear()
                if received is not None:
                    row["decoded_to_log_ms"] = (time.perf_counter() - received) * 1000
                log.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")
                log.flush()
                update(row)
        except KeyboardInterrupt:
            stop.set()
        except Exception:
            end_state = "error"
            raise
        finally:
            frames.close()
            if panels:
                write_image(out / "contact-final.png", np.vstack(panels))
            if stop.is_set():
                end_state = "stopped"
            summary = dict(event="summary", status=end_state, counts=dict(counts),
                           processed=sum(counts.values()), actions_executed=0)
            if neural is not None:
                wall = time.perf_counter() - wall_start
                summary.update(pipeline_wall_s=wall, process_cpu_s=time.process_time() - cpu_start,
                               gpu_peak_allocated_bytes=torch.cuda.max_memory_allocated(),
                               gpu_peak_reserved_bytes=torch.cuda.max_memory_reserved())
            log.write(json.dumps(summary) + "\n")
            update(f"{end_state.capitalize()} · {summary['processed']} frames · {counts['proposal']} proposals · {out}")


def window(args):
    import tkinter as tk
    from tkinter import ttk

    root = tk.Tk()
    root.title("Clash-AI-Next · Read-only analysis")
    root.minsize(630, 400)
    panel = ttk.Frame(root, padding=16)
    panel.pack(fill="both", expand=True)
    panel.columnconfigure(1, weight=1)
    events = queue.SimpleQueue()
    stop = threading.Event()
    worker = None
    closing = False
    devices = {}
    selected = tk.StringVar()
    profile = tk.StringVar(value=args.profile)
    engine = tk.StringVar(value=ENGINE_NAMES[args.engine])
    resolution = tk.IntVar(value=args.resolution)
    state = tk.StringVar(value="Select an authorized USB phone")
    metrics = tk.StringVar(value="Waiting to start")
    coverage = tk.StringVar()
    hand_rows = [tk.StringVar(value="—") for _ in range(4)]

    def refresh():
        try:
            devices.clear()
            devices.update(usb_devices())
            chooser["values"] = list(devices)
            supported = next((k for k, v in devices.items() if v == args.device), None)
            selected.set(supported or next(iter(devices), ""))
            state.set("USB phone available" if devices else "USB phone missing or unauthorized")
        except RuntimeError as exc:
            state.set(str(exc))

    def start():
        nonlocal worker
        if selected.get() not in devices:
            state.set("Refresh USB devices and authorize debugging on the phone")
            return
        engine_key = next(key for key, label in ENGINE_NAMES.items() if label == engine.get())
        try:
            validate_selection(engine_key, profile.get())
        except RuntimeError as exc:
            state.set(str(exc))
            return
        stop.clear()
        settings = argparse.Namespace(**vars(args))
        settings.device, settings.profile, settings.resolution = devices[selected.get()], profile.get(), resolution.get()
        settings.engine = engine_key
        if engine_key == "native":
            settings.katacr_hud = None
        for control in (chooser, profiles, sizes, engines, refresh_button, start_button):
            control.state(["disabled"])
        stop_button.state(["!disabled"])
        state.set("Starting")
        metrics.set("Waiting for frames")
        for value in hand_rows:
            value.set("—")

        def task():
            try:
                run(settings, stop, events.put)
            except Exception as exc:
                events.put(f"Analysis stopped: {exc}")
            finally:
                events.put(None)

        worker = threading.Thread(target=task)
        worker.start()

    def poll():
        while not events.empty():
            event = events.get()
            if event is None:
                for control in (chooser, profiles, sizes, engines, refresh_button, start_button):
                    control.state(["!disabled"])
                stop_button.state(["disabled"])
                if closing:
                    root.destroy()
                    return
            elif isinstance(event, str):
                state.set(event)
            else:
                for i, value in enumerate(hand_rows):
                    entry = event["slots"][i] if event["slots"] else None
                    if entry and entry["candidates"]:
                        label, score = entry["candidates"][0]
                        reading = entry["card"] or f"{entry['status']} ({label})"
                        value.set(f"{reading} | {score:.2f} | margin {entry['margin']:.2f} | "
                                  f"{'ready' if entry['ready'] else 'unavailable'}")
                    else:
                        value.set("—")
                decision = event["decision"]
                proposal = f"{decision['card']} at ({decision['x']:.2f}, {decision['y']:.2f})" if (
                    decision and event["outcome"] == "proposal"
                ) else event["outcome"].replace("_", " ")
                elixir = event["elixir"] if event["elixir"] is not None else "—"
                metrics.set(f"Elixir {elixir} · {len(event['units'])} units · "
                            f"{event['processing_ms']:.1f} ms\n{proposal}")
                if event.get("engine") == "cr-bot":
                    latency = event.get("inference_ms")
                    line = f"{latency:.2f} ms inference" if latency is not None else event.get("wait_reason", "")
                    metrics.set(f"{metrics.get()}\nObservation {event['observation']} · {line}")
        root.after(100, poll)

    def close():
        nonlocal closing
        if worker and worker.is_alive():
            closing = True
            stop.set()
            state.set("Stopping")
        else:
            root.destroy()

    ttk.Label(panel, text="Read-only analysis").grid(row=0, columnspan=3, sticky="w")
    ttk.Label(panel, text="USB device").grid(row=1, column=0, sticky="w")
    chooser = ttk.Combobox(panel, textvariable=selected, state="readonly")
    chooser.grid(row=1, column=1, sticky="ew", padx=8, pady=4)
    refresh_button = ttk.Button(panel, text="Refresh", command=refresh)
    refresh_button.grid(row=1, column=2)
    ttk.Label(panel, text="Deck profile").grid(row=2, column=0, sticky="w")
    profiles = ttk.Combobox(panel, values=("phone", "native", "hog26"), textvariable=profile, state="readonly")
    profiles.grid(row=2, column=1, sticky="ew", padx=8, pady=4)
    def show_coverage(*_):
        engine_key = next(key for key, label in ENGINE_NAMES.items() if label == engine.get())
        try:
            validate_selection(engine_key, profile.get())
        except RuntimeError as exc:
            coverage.set(str(exc))
            return
        coverage.set({
            "phone": "Warning: Phone deck has partial tactical support (Witch only)",
            "native": "Native eight-card deck",
            "hog26": "Hog 2.6 base forms · screen observations · proposals only",
        }[profile.get()])
    profile.trace_add("write", show_coverage)
    engine.trace_add("write", show_coverage)
    show_coverage()
    ttk.Label(panel, textvariable=coverage, wraplength=565).grid(row=11, columnspan=3, sticky="w")
    ttk.Label(panel, text="AI engine").grid(row=12, column=0, sticky="w", pady=4)
    engines = ttk.Combobox(panel, values=list(ENGINE_NAMES.values()), textvariable=engine, state="readonly")
    engines.grid(row=12, column=1, sticky="ew", padx=8)
    ttk.Label(panel, text="Capture height").grid(row=3, column=0, sticky="w")
    sizes = ttk.Combobox(panel, values=(1280, 1920, 2688), textvariable=resolution, state="readonly")
    sizes.grid(row=3, column=1, sticky="ew", padx=8, pady=4)
    for i, value in enumerate(hand_rows, 1):
        ttk.Label(panel, text=f"Slot {i}").grid(row=3+i, column=0, sticky="w", pady=4)
        ttk.Label(panel, textvariable=value).grid(row=3+i, column=1, columnspan=2, sticky="w", padx=8)
    ttk.Label(panel, textvariable=metrics).grid(row=8, columnspan=3, sticky="w", pady=10)
    ttk.Label(panel, textvariable=state, wraplength=565).grid(row=9, columnspan=3, sticky="w")
    start_button = ttk.Button(panel, text="Start", command=start)
    start_button.grid(row=10, column=0, pady=12)
    stop_button = ttk.Button(panel, text="Stop", command=stop.set)
    stop_button.grid(row=10, column=1, sticky="w", padx=8)
    stop_button.state(["disabled"])
    root.protocol("WM_DELETE_WINDOW", close)
    refresh()
    poll()
    root.mainloop()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gui", action="store_true")
    parser.add_argument("--device")
    parser.add_argument("--profile", choices=("phone", "native", "hog26"), default="phone")
    parser.add_argument("--engine", choices=ENGINE_NAMES, default="native")
    parser.add_argument("--policy-device", choices=("cpu", "cuda"), default="cuda")
    parser.add_argument("--evidence", type=Path, help="Reviewed telemetry keyed to the exact replay SHA-256")
    parser.add_argument("--katacr-hud", nargs=3, type=Path, metavar=("PYTHON", "SOURCE", "OVERLAY"),
                        help="Use the local KataCR runtime for visual health bars and deployment clocks")
    parser.add_argument("--opening-ocr", type=Path, help="Local Tesseract executable for the English FIGHT! banner and fixed timer fallback")
    parser.add_argument("--cr-bot-shadow", action="store_true",
                        help="Use upstream missing-data conventions for offline diagnostics")
    parser.add_argument("--hud-device", choices=("cpu", "cuda:0"), default="cuda:0")
    parser.add_argument("--resolution", type=int, choices=(1280, 1920, 2688), default=1280)
    parser.add_argument("--source", type=Path, help="PNG folder or recorded video. Uses no device.")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--duration", type=float)
    parser.add_argument("--interval", type=float, default=0.15)
    parser.add_argument("--folder-fps", type=float, default=3.48, help="Timestamp approximation for numbered PNGs")
    parser.add_argument("--save-images", action="store_true", help="Save full frames and crops locally")
    args = parser.parse_args()
    if args.folder_fps <= 0 or args.interval <= 0 or (args.duration is not None and args.duration <= 0):
        parser.error("Use positive timing parameters")
    if args.gui and args.source:
        parser.error("Use the console for offline files")
    if args.gui:
        window(args)
    else:
        run(args, threading.Event(), lambda message: print(message, flush=True) if isinstance(message, str) else None)


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, subprocess.SubprocessError) as exc:
        sys.exit(f"Read-only analysis: {exc}")
