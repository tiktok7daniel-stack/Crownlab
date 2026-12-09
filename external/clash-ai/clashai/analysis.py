"""Shared read-only live and offline frame analysis."""
from __future__ import annotations

from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import time

import cv2

from clashai import battle, hand
from clashai.brain import Brain, playable_cards
from clashai.cards import DECK
from clashai.detect_yolo import Detector

ROOT = Path(__file__).resolve().parents[1]
MODEL_FILES = (
    "models/yolo/clashai_yolo11s.pt", "models/yolo/clashai_yolo11s.json",
    "models/placement/model.pt", "models/placement/meta.json",
)
PHONE_LABELS = ROOT / "reports" / "handoff" / "phone-card-labels.json"
STALE_SECONDS = 0.75


def load_profile(name: str) -> hand.HandRecognizer:
    if name == "native":
        return hand.HandRecognizer()
    if name != "phone":
        raise ValueError(f"Unknown deck profile: {name}")
    labels = json.loads(PHONE_LABELS.read_text(encoding="utf-8-sig"))
    templates = []
    for number, cards in labels["calibration"].items():
        path = ROOT / labels["evidence"] / f"frame_{int(number):05}.png"
        frame = cv2.imread(str(path))
        if frame is None:
            raise RuntimeError(f"Restore the phone profile calibration frame: {path}")
        for slot, card in enumerate(cards):
            x0, y0, x1, y1 = hand.card_crop_box(frame, slot, proportional=True)
            templates.append((card or "empty", hand._feat(frame[y0:y1, x0:x1])))
    return hand.HandRecognizer(templates, threshold=0.62, proportional=True, phone_badge=True)


def verify_models() -> str:
    import torch

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is unavailable in .venv-yolo. Check the NVIDIA driver and CUDA PyTorch installation.")
    spec = json.loads((ROOT / "reports" / "MODEL_MANIFEST.json").read_text(encoding="utf-8"))
    expected = {entry["path"]: entry["sha256"] for entry in spec["files"]}
    for name in MODEL_FILES:
        path = ROOT / name
        if not path.is_file():
            raise RuntimeError(f"Restore required model file: {path}")
        with path.open("rb") as model:
            if hashlib.file_digest(model, "sha256").hexdigest() != expected[name]:
                raise RuntimeError(f"Model hash does not match the baseline manifest: {path}")
    return torch.cuda.get_device_name(0)


def stale(received: float | None, now: float) -> bool:
    return received is not None and not 0 <= now - received <= STALE_SECONDS


class Analysis:
    def __init__(self, recognizer, detector=None, brain=None, neural=None):
        self.recognizer = recognizer
        self.detector = detector if detector is not None else Detector(
            weights=str(ROOT / MODEL_FILES[0]), track=True
        )
        self.neural = neural
        self.brain = brain
        if self.brain is None and neural is None:
            self.brain = Brain()
        self.prev_battle_time = None
        self.outside_since = None

    def process(self, img, number: int, elapsed: float, received: float | None = None) -> dict:
        start = time.perf_counter()
        h, w = img.shape[:2]
        row = dict(frame=number, elapsed_s=elapsed, width=w, height=h, battle=None,
                   slots=[], elixir=None, playable={}, units=[], brain_units=[], decision=None,
                   outcome="stale_frame", wait_reason=None, detector_ms=None)
        previous_neural_decision = self.neural.last_decision if self.neural is not None else None
        if not stale(received, start):
            self._analyze(img, elapsed, row)
        end = time.perf_counter()
        if received is not None:
            row["decoded_frame_age_ms"] = (end - received) * 1000
            if row["battle"] and stale(received, end):
                if self.neural is not None:
                    self.neural.reset_recurrent()
                    self.neural.last_decision = previous_neural_decision
                    row["decision_event"] = False
                if row["decision"] is not None:
                    row["outcome"] = "proposal_rejected"
                    row["wait_reason"] = "stale_after_processing"
                else:
                    row["outcome"] = "stale_frame"
                if self.neural is not None:
                    row.update(decision=None, observation="stale")
                    row.pop("execution_preview", None)
                    row.pop("diagnostic_decision", None)
        row["processing_ms"] = (end - start) * 1000
        return row

    def _analyze(self, img, elapsed, row):
        standard_hud = bool(battle.in_battle(img))
        automatic = getattr(self.neural, "automatic", None)
        full_hud = not standard_hud and automatic is not None and automatic.full_elixir_hud(img, elapsed)
        row["battle"] = standard_hud or full_hud
        if full_hud:
            row["battle_hud"] = "full_elixir_continuation"
        if not row["battle"]:
            if self.outside_since is None:
                self.outside_since = elapsed
            row["outcome"] = "outside_battle"
            return
        if self.outside_since is not None and elapsed - self.outside_since > 3 and self.prev_battle_time is not None:
            self.detector.reset()
            if self.neural is None:
                self.brain = Brain()
            else:
                self.neural.reset()
            self.prev_battle_time = None
        self.outside_since = None
        if self.neural is not None and self.neural.duplicate(img, row["frame"], elapsed):
            row.update(outcome="duplicate_frame", wait_reason="duplicate or non-increasing frame")
            return
        fps = 4.0 if self.prev_battle_time is None else 1 / max(elapsed - self.prev_battle_time, 0.001)
        self.prev_battle_time = elapsed
        slots = self.recognizer.read(img)
        elixir = 10.0 if full_hud else battle.read_elixir(img)
        detector_start = time.perf_counter()
        units = self.detector(img, t=elapsed)
        row["detector_ms"] = (time.perf_counter() - detector_start) * 1000
        if self.neural is not None:
            self.neural.analyze(img, row["frame"], elapsed, slots, elixir, units, row,
                                getattr(self.detector, "hud_boxes", ()))
            return
        recognized = [slot.card for slot in slots]
        # Feed only cards the native tactical rules actually support. Unsupported labels stay visible in the log/UI.
        known_hand = [card if card in DECK else None for card in recognized]
        ready = [slot.ready for slot in slots]
        playable = playable_cards(known_hand, ready, elixir)
        seen = Brain.to_seen(units, row["width"], row["height"], self.detector.trails, fps)
        decision = self.brain.decide(seen, known_hand, ready, elixir, elapsed)
        row.update(slots=[asdict(slot) for slot in slots], elixir=elixir, playable=playable,
                   units=[asdict(unit) for unit in units], brain_units=[asdict(unit) for unit in self.brain.last_seen],
                   tactical_hand=known_hand, decision=asdict(decision) if decision else None)
        if decision:
            if playable.get(decision.card) != decision.slot:
                row.update(outcome="proposal_rejected", wait_reason="proposal_card_not_playable")
            elif not (0 <= decision.x <= 1 and 0 <= decision.y <= 1):
                row.update(outcome="proposal_rejected", wait_reason="proposal_outside_frame")
            else:
                row["outcome"] = "proposal"
        elif not any(recognized):
            row["outcome"] = "no_recognized_cards"
        elif not any(known_hand):
            row["outcome"] = "no_supported_cards"
        elif not playable:
            row["outcome"] = "no_playable_cards"
        else:
            row["outcome"] = "brain_returned_none"
        if decision is None:
            row["wait_reason"] = getattr(self.brain, "last_wait_reason", None)
