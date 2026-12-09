"""Reconnaissance des 4 cartes en main par comparaison à des exemples.

Comparaison en niveaux de gris normalisés : marche aussi pour une carte grisée
(pas assez d'élixir). Exemples dans assets/card_templates.npz, extraits d'un vrai
combat (script : scripts/build_card_templates.py à venir pour d'autres decks).
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from clashai import battle as B

_T = np.load(Path(__file__).resolve().parents[1] / "assets/card_templates.npz")
SIZE = (56, 72)


def _feat(crop: np.ndarray) -> np.ndarray:
    g = cv2.cvtColor(cv2.resize(crop, SIZE), cv2.COLOR_BGR2GRAY)[:52].astype(np.float32)
    g = (g - g.mean()) / (g.std() + 1e-6)
    return g.ravel() / np.sqrt(g.size)


from clashai.cards import DECK  # noqa: E402

# seulement les cartes du deck actuel (+ emplacement vide) : une ancienne carte retirée
# du deck ne doit pas « capter » la nouvelle
_KEEP = [i for i, l in enumerate(_T["labels"]) if str(l) in DECK or str(l) == "empty"]
_IMAGES_CACHE = _T["images"]
_FEATS = np.stack([_feat(_IMAGES_CACHE[i]) for i in _KEEP])
_LABELS = _T["labels"][_KEEP]


def card_crop_box(img: np.ndarray, slot: int, *, proportional: bool = False) -> tuple[int, int, int, int]:
    x0, y0, x1, y1 = B.card_box(img, slot)
    # Keep the 5 px inset of the 578 × 1280 reference HUD as a fraction of each ROI.
    dx, dy = (round(5 * (x1 - x0) / 92), round(5 * (y1 - y0) / 115)) if proportional else (5, 5)
    return x0 + dx, y0 + dy, x1 - dx, y1 - dy


def card_crop(img: np.ndarray, slot: int) -> np.ndarray:
    x0, y0, x1, y1 = card_crop_box(img, slot)
    return img[y0:y1, x0:x1]


def card_readiness(img: np.ndarray, slot: int) -> bool:
    """Read the magenta cost badge inside the phone HUD card, excluding its background."""
    x0, y0, x1, y1 = B.card_box(img, slot)
    dy, dx = y1 - y0, x1 - x0
    cx = (x0 + x1) // 2
    half_width = max(1, round(dx * 0.12))
    badge = img[y0 + round(dy * 0.80):y0 + round(dy * 0.996), cx - half_width:cx + half_width]
    if not badge.size:
        return False
    blue, green, red = badge.astype(np.int16).transpose(2, 0, 1)
    magenta = (red > 110) & (blue > 85) & (red - green > 45) & (blue - green > 35)
    return bool(magenta.mean() >= 0.20)


@dataclass
class SlotReading:
    box: tuple[int, int, int, int]
    candidates: list[tuple[str, float]]
    margin: float
    threshold: float
    margin_threshold: float
    card: str | None
    status: str
    ready: bool


class HandRecognizer:
    """An explicit template bank for diagnostics and read-only analysis."""

    def __init__(self, examples=None, *, threshold=0.55, margin=0.08, proportional=False, phone_badge=False):
        labels, features = (_LABELS, _FEATS) if examples is None else zip(*examples)
        self.names, self.label_indices = np.unique(labels, return_inverse=True)
        self.features = np.asarray(features, dtype=np.float32)
        if len(self.names) < 2:
            raise ValueError("A hand profile needs at least two distinct template labels")
        self.threshold, self.margin = threshold, margin
        self.proportional, self.phone_badge = proportional, phone_badge

    def read(self, img: np.ndarray, *, reject_duplicates=True) -> list[SlotReading]:
        slots = [self._read_slot(img, slot) for slot in range(4)]
        if reject_duplicates:
            for name in {s.card for s in slots if s.card is not None}:
                matching = [s for s in slots if s.card == name]
                if len(matching) > 1:
                    for reading in matching:
                        reading.card = None
                        reading.status = "duplicate"
        return slots

    def _read_slot(self, img: np.ndarray, slot: int) -> SlotReading:
        box = card_crop_box(img, slot, proportional=self.proportional)
        x0, y0, x1, y1 = box
        if x1 <= x0 or y1 <= y0:
            return SlotReading(box, [], 0.0, self.threshold, self.margin, None, "crop_empty", False)
        ready = card_readiness(img, slot) if self.phone_badge else bool(B.card_ready(img, slot))
        scores = np.full(len(self.names), -np.inf)
        np.maximum.at(scores, self.label_indices, self.features @ _feat(img[y0:y1, x0:x1]))
        order = np.argsort(-scores, kind="stable")[:3]
        candidates = [(str(self.names[i]), float(scores[i])) for i in order]
        best, score = candidates[0]
        margin = score - candidates[1][1]
        if score < self.threshold:
            status = "below_threshold"
        elif margin < self.margin:
            status = "ambiguous"
        elif best == "empty":
            status = "empty"
        else:
            status = "recognized"
        return SlotReading(box, candidates, margin, self.threshold, self.margin,
                           best if status == "recognized" else None, status, ready)


def identify(crop: np.ndarray) -> tuple[str, float]:
    """(nom de la carte, score de ressemblance 0-1)."""
    s = _FEATS @ _feat(crop)
    i = int(s.argmax())
    return str(_LABELS[i]), float(s[i])


def read_hand(img: np.ndarray, min_score: float = 0.55) -> list[str | None]:
    """Les 4 cartes en main (None si illisible ou emplacement vide)."""
    out = []
    for slot in range(4):
        name, score = identify(card_crop(img, slot))
        out.append(name if score >= min_score and name != "empty" else None)
    return out


def known_cards() -> set[str]:
    return set(str(x) for x in _LABELS)


def learn(crop: np.ndarray, name: str) -> None:
    """Ajoute un exemple (carte nouvellement mise dans le deck) et l'enregistre."""
    global _FEATS, _LABELS
    img = cv2.resize(crop, SIZE)
    _FEATS = np.vstack([_FEATS, _feat(img)[None]])
    _LABELS = np.append(_LABELS, name)
    path = Path(__file__).resolve().parents[1] / "assets/card_templates.npz"
    old = np.load(path)
    np.savez_compressed(path, images=np.concatenate([old["images"], img[None]]),
                        labels=np.append(old["labels"], name))
