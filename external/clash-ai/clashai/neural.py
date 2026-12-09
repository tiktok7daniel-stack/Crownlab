"""Pinned CR-Bot actor and exact-deck observation admission for read-only analysis."""
from __future__ import annotations

from dataclasses import asdict
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys
import time

import cv2
import numpy as np

from clashai import hand
from clashai.actions import placement_target
from clashai.tiles import PHONE

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = ROOT / "third_party/cr-bot"
CHECKPOINT = ROOT / "models/neural/cr-bot-v0.5.pt"
SOURCE_REVISION = "f0596754ee4ff320f1b670da6aa703f478ae756e"
CHECKPOINT_SHA256 = "cb63215b5f4809fec330faacfd90dc76d451e39bf4cdda5d206159e89ccddb42"
DECK = frozenset(("hog-rider", "cannon", "musketeer", "skeletons", "ice-golem", "ice-spirit", "fireball", "log"))
UNIT_ALIASES = {"skeleton": "skeletons", "bat": "bats", "archer": "archers", "minion": "minions"}
TOWER_LABELS = {"king-tower", "queen-tower", "cannoneer-tower", "dagger-duchess-tower"}


def sha256(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def validate_selection(engine, profile):
    if engine == "cr-bot" and profile != "hog26":
        raise RuntimeError("CR-Bot requires the base-form Hog 2.6 deck. Select hog26 or select Native Brain explicitly.")
    if engine == "native" and profile == "hog26":
        raise RuntimeError("Native Brain does not support the Hog 2.6 profile. Select CR-Bot or another deck.")


@lru_cache(maxsize=1)
def _load_upstream():
    if not (UPSTREAM / "src/cr_bot").is_dir():
        raise RuntimeError(f"Restore CR-Bot v0.5 source to {UPSTREAM}")
    actual = subprocess.check_output(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"], text=True).strip()
    if actual != SOURCE_REVISION:
        raise RuntimeError(f"CR-Bot source revision {actual} differs from pinned v0.5")
    if subprocess.check_output(
        ["git", "-C", str(UPSTREAM), "status", "--porcelain", "--untracked-files=no"], text=True
    ).strip():
        raise RuntimeError("Pinned CR-Bot checkout has modified tracked files")
    sys.path[:0] = [str(UPSTREAM), str(UPSTREAM / "src")]


class HogRecognition:
    """Reuse the released hand/next HUD classifiers. Keep the existing arena detector."""
    def __init__(self):
        _load_upstream()
        from cr_bot.vision import image_utils
        self.hud = image_utils

    @staticmethod
    def _box(img, roi):
        x, y, w, h = roi
        sy, sx = img.shape[0] / 2400, img.shape[1] / 1080
        return round(x*sx), round(y*sy), round((x+w)*sx), round((y+h)*sy)

    @classmethod
    def _scaled(cls, img, roi):
        x0, y0, x1, y1 = cls._box(img, roi)
        return cv2.resize(img[y0:y1, x0:x1], roi[2:])

    def read(self, img):
        from cr_bot.domain.rois import ROIS

        tiles = [self._scaled(img, ROIS[f"hand_card_slot_{i}"]) for i in range(1, 5)]
        predictions = self.hud._classify_cards_with_model(
            tiles, self.hud.HAND_CLASSIFIER_PATH, crop_roi=self.hud.HAND_CARD_ART_ROI,
        )
        slots = []
        for i, ((label, confidence), tile) in enumerate(zip(predictions, tiles, strict=True)):
            score = 0.0 if confidence is None else confidence / 100
            # The upstream normalizer folds hero/evolution variants into base names. Keep the raw label.
            name = "log" if label == "the-log" else label
            form_warning = self._unsupported_form(name, tile)
            accepted = name if name in DECK and score >= 0.95 and not form_warning else None
            x, y, _, _ = ROIS[f"hand_card_slot_{i+1}"]
            ax, ay, aw, ah = self.hud.HAND_CARD_ART_ROI
            slots.append(hand.SlotReading(
                self._box(img, (x + ax, y + ay, aw, ah)),
                [(str(name), score)] if name else [], 0.0, 0.95, 0.0, accepted,
                "recognized" if accepted else "unsupported_form" if form_warning else "unknown_card",
                hand.card_readiness(img, i),
            ))
        return slots

    def next_card(self, img):
        return self.next_card_state(img)[0]

    def next_card_state(self, img):
        from cr_bot.domain.rois import ROIS

        tile = self._scaled(img, ROIS["next_card_slot"])
        label, confidence = self.hud._classify_card_with_model(tile, self.hud.NEXT_CLASSIFIER_PATH)
        name = "log" if label == "the-log" else label
        unsupported = self._unsupported_form(name, tile)
        if name in DECK and confidence is not None and confidence >= 95 and not unsupported:
            return name, False
        return None, unsupported

    def _unsupported_form(self, name, tile):
        explicit = bool(name and (name.startswith("evo-") or name.endswith(("-ev1", "-evolution", "-hero"))))
        return explicit or self.hud._is_evolved_slot(tile)[0]


class ReviewedTelemetry:
    """Exact-file frame annotations for fields the common HUD does not establish."""
    def __init__(self, path=None, source=None):
        self.frames = {}
        if path is not None:
            if source is None or not source.is_file():
                raise RuntimeError("Reviewed telemetry requires its original video file")
            document = json.loads(path.read_text(encoding="utf-8-sig"))
            if document["source_sha256"] != sha256(source):
                raise RuntimeError("Reviewed telemetry does not match the video SHA-256")
            if set(document["base_deck"]) != DECK or len(document["base_deck"]) != 8:
                raise RuntimeError("Reviewed telemetry must declare all eight supported base forms")
            self.frames = document["frames"]


class CrBotPolicy:
    def __init__(self, device="cuda"):
        import torch
        _load_upstream()
        if not CHECKPOINT.is_file() or CHECKPOINT.stat().st_size != 25001630 or sha256(CHECKPOINT) != CHECKPOINT_SHA256:
            raise RuntimeError(f"Restore the verified CR-Bot checkpoint at {CHECKPOINT}")
        from simulator.rl.prototype import load_prototype_checkpoint
        from simulator.rl.shadow import ShadowPolicyRunner
        from simulator.roster import PLAYER_DECK

        if set(PLAYER_DECK) != DECK:
            raise RuntimeError("CR-Bot source deck differs from the supported profile")
        if device == "cuda" and not torch.cuda.is_available():
            raise RuntimeError("CUDA is unavailable for CR-Bot. Select CPU explicitly.")
        start = time.perf_counter()
        learner, config, self.metadata = load_prototype_checkpoint(CHECKPOINT, device=device, restore_rng=False)
        self.interval = config.decision_interval_us / 1_000_000
        self.runner = ShadowPolicyRunner(learner)
        self.load_ms = (time.perf_counter() - start) * 1000
        self.device = learner.device
        self.reset()

    def reset(self):
        self.runner._state = self.runner.learner.initial_rollout_state(1)
        self.runner._reset_pending = True
        self.previous_time = None

    def decide(self, observation):
        start = time.perf_counter()
        actions, scores, _ = self.runner._deterministic_actor_step(observation)
        mode = actions.mode[0, 0].item()
        score = float(scores[0, 0].item())
        if not math.isfinite(score):
            raise ValueError("Non-finite action score")
        if mode == 0 and observation.legal_wait:
            return ("WAIT", None, None), (time.perf_counter() - start) * 1000
        if mode == 1:
            slot = int(actions.card_slot[0, 0].item())
            row, col = (int(value) for value in actions.placement[0, 0].tolist())
            if 0 <= slot < 4 and 0 <= row < 32 and 0 <= col < 18 and observation.legal_play[slot, row, col]:
                return ("PLAY", slot, (col, row)), (time.perf_counter() - start) * 1000
        raise ValueError("CR-Bot returned an action outside the admitted observation mask")


def _position(value, original_start, original_extent, model_start, model_extent):
    return model_start + (value - original_start) * model_extent / original_extent


def visual_observation(cards, ready, elixir, units, image_shape, telemetry, tracker=None, *, shadow=False):
    """Populate only public inputs. Opponent elixir is the upstream public-event estimate."""
    known = [card for card in cards if card is not None]
    if (len(cards) != 4 or len(set(known)) != len(known) or any(card not in DECK for card in known)
            or (not shadow and len(known) != 4)):
        raise ValueError("Four distinct supported base-form cards are required")
    if len(ready) != 4 or any(type(value) is not bool for value in ready) or not math.isfinite(elixir) or not 0 <= elixir <= 10:
        raise ValueError("Own readiness or elixir is missing")
    if telemetry["hand"] != cards or telemetry["ready"] != ready:
        raise ValueError("Hand or readiness disagrees with the reviewed frame")
    digit = telemetry["elixir_display"]
    proven_meter = tracker is not None and telemetry.get("elixir_bar_verified") is True
    if (digit is None and not (shadow or proven_meter)) or (digit is not None and abs(elixir - digit) > 1):
        raise ValueError("Elixir differs from the visible integer by over one unit")
    next_card = telemetry["next_card"]
    if not (next_card is None and shadow) and (next_card not in DECK or next_card in cards):
        raise ValueError("Next card is not a distinct supported base form")
    remaining = telemetry["time_left"]
    phase = telemetry["phase"]
    overtime = phase in {"overtime", "triple_elixir"}
    if (type(remaining) is not int or not 0 < remaining <= (120 if overtime else 180)
            or phase not in {"regulation", "double_elixir", "overtime", "triple_elixir"}):
        raise ValueError("A valid public battle timer and phase are required")
    if tracker is None and (phase != "regulation" or not telemetry["enemy_history_reviewed"]):
        raise ValueError("Public opponent deployment history is missing")
    towers = telemetry["tower_hp"]
    active = telemetry["king_active"]
    if (len(towers) != 6 or len(active) != 2 or any(type(x) is not bool for x in active)
            or any(towers[i] is None for i in (0, 2, 3, 5))
            or any(enabled and towers[i] is None for enabled, i in zip(active, (1, 4), strict=True))
            or any(x is not None and (type(x) is not int or not 0 <= x <= 10000) for x in towers)):
        raise ValueError("tower HP: support tower or active King HP is missing")

    from cr_bot.domain.card_metadata import CARD_METADATA
    from cr_bot.domain.game_state import Detection, GameState, HudState, Match, PrincessTowerState
    from cr_bot.features.action_space import ACTION_GRID
    from cr_bot.trackers.enemy_cards.elixir import EnemyElixirEstimator
    from simulator.observation_v2 import PolicyObservationV2
    from simulator.physical_lab.policy_bridge import observation_v2_from_game_state
    from cr_bot.domain.troop_hp_level16 import get_unit_hp_level16

    if tracker is None:
        estimator = EnemyElixirEstimator()
        last_time = 180
        estimator.start_match(180, 300)
        public_seen = set()
        for seconds_left, card in [*telemetry["enemy_plays"], (remaining, None)]:
            if not isinstance(seconds_left, int) or not remaining <= seconds_left <= last_time:
                raise ValueError("Public deployments must use chronological regulation time")
            for tick in range(last_time - 1, seconds_left - 1, -1):
                estimator.update(tick + 120)
            last_time = seconds_left
            if card is not None:
                metadata = CARD_METADATA.get(card)
                cost = metadata.get("elixir_cost") if metadata else None
                if type(cost) is not int or type(metadata.get("id")) is not int:
                    raise ValueError(f"No public estimate metadata for {card}")
                estimator.spend(cost)
                public_seen.add(metadata["id"])
        estimate = estimator.value
    else:
        public_seen = tracker.confirmed_seen_cards
        estimate = tracker.elixir_enemy_est
        if estimate is None or not 0 <= estimate <= 10:
            raise ValueError("Public opponent elixir estimate is missing")

    hud = HudState(remaining, overtime, elixir, cards, next_card, towers[:3], towers[3:],
                   PrincessTowerState(towers[0] > 0, towers[2] > 0, towers[3] > 0, towers[5] > 0))
    teams = {True: [], False: []}
    h, w = image_shape[:2]
    health = telemetry.get("unit_hp_fraction", {})
    for unit in units:
        if unit.coasted or unit.name in TOWER_LABELS:
            continue
        name = UNIT_ALIASES.get(unit.name, unit.name)
        if name not in CARD_METADATA:
            raise ValueError(f"No CR-Bot entity representation for {unit.name}")
        hp = health.get(str(unit.track_id))
        if hp is None and shadow:
            # The original match_from_dict uses the level-16 table for an unpaired troop.
            hp = get_unit_hp_level16(name)
        elif not isinstance(hp, (int, float)) or not 0 < hp <= 1:
            raise ValueError(f"unit HP: no visible health for {unit.name} #{unit.track_id}")
        x1, y1, x2, y2 = unit.box
        x = _position((x1+x2)/2/w, PHONE.x0, PHONE.tw*18, ACTION_GRID.x0, ACTION_GRID.width)
        y = _position(y2/h, PHONE.y0, PHONE.th*32, ACTION_GRID.y0, ACTION_GRID.height)
        if ACTION_GRID.norm_to_cell(x, y) is None:
            raise ValueError(f"Entity {unit.name} is outside the calibrated grid")
        teams[unit.enemy].append(Match(Detection(unit.track_id, name, "enemy" if unit.enemy else "ally",
                                                unit.conf, x, y, x, y, x, y, hp), None))
    game = GameState(hud, remaining if overtime else remaining+120, teams[False], teams[True], sorted(public_seen),
                     estimate, active[0], active[1], True)
    obs = observation_v2_from_game_state(game, arena_px=(0.0, 0.0, 1.0, 1.0))
    mask = obs.legal_play & np.asarray(ready, dtype=bool)[:, None, None]
    return PolicyObservationV2(obs.board, obs.global_vector, obs.entity_tokens, obs.entity_mask, mask, obs.legal_wait), estimate


class NeuralAnalysis:
    def __init__(self, policy, telemetry, recognizer, automatic=None):
        self.policy = policy
        self.telemetry = telemetry
        self.recognizer = recognizer
        self.automatic = automatic
        self.shadow = bool(getattr(automatic, "shadow", False))
        self.last_frame = None
        self.last_decision = None

    def reset(self):
        self.reset_recurrent()
        self.last_frame = None
        self.last_decision = None
        if self.automatic is not None:
            self.automatic.reset()

    def reset_recurrent(self):
        self.policy.reset()

    def duplicate(self, img, number, elapsed):
        if self.automatic is None:
            return False
        fingerprint = hashlib.blake2b(np.ascontiguousarray(img), digest_size=16).digest()
        last = self.last_frame
        if last is not None and (number <= last[0] or elapsed <= last[1] or fingerprint == last[2]):
            return True
        self.last_frame = number, elapsed, fingerprint
        return False

    def analyze(self, img, number, elapsed, slots, elixir, units, row, hud_boxes=()):
        cards = [slot.card for slot in slots]
        ready = [slot.ready for slot in slots]
        row.update(observation="rejected", decision=None, outcome="observation_rejected",
                   slots=[asdict(slot) for slot in slots], elixir=elixir, units=[asdict(unit) for unit in units],
                   inference_ms=None, tactical_hand=cards, engine="cr-bot")
        try:
            if self.automatic is None:
                telemetry = self.telemetry.frames.get(str(number))
                if telemetry is None:
                    raise ValueError("Missing reviewed next-card, timer, tower HP and public deployment history for this frame")
                row["next_card"] = self.recognizer.next_card(img)
                if row["next_card"] != telemetry["next_card"]:
                    raise ValueError("Next-card classifier disagrees with the reviewed preview")
                tracker = None
            else:
                row["next_card"], next_special = self.recognizer.next_card_state(img)
                telemetry, tracker = self.automatic.read(
                    img, elapsed, cards, ready, units, hud_boxes, row["next_card"], row,
                )
                if next_special or any(
                    slot.status == "unsupported_form" or (self.shadow and any(
                        score >= .95 and name not in DECK and name.lower() not in {"none", "empty"}
                        for name, score in slot.candidates
                    )) for slot in slots
                ):
                    raise ValueError("hand: unsupported card form")
            observation, estimate = visual_observation(
                cards, ready, elixir, telemetry.get("visible_units", units), img.shape, telemetry, tracker, shadow=self.shadow,
            )
        except (ValueError, KeyError, TypeError) as exc:
            row["wait_reason"] = str(exc)
            return
        max_gap = self.policy.interval * 1.5 if self.automatic is not None else 2
        if self.policy.previous_time is not None and not 0 < elapsed - self.policy.previous_time <= max_gap:
            self.reset_recurrent()
            row["recurrent_reset"] = "gap_between_admitted_samples"
        row.update(observation="diagnostic" if self.shadow else "admitted", enemy_elixir_estimate=estimate,
                   public_time_left_s=telemetry["time_left"],
                   observation_provenance=("CR-Bot shadow diagnostic" if self.shadow else
                                           "automatic public screen" if tracker is not None else
                                           "screen + reviewed public HUD/history"),
                   playable={cards[i]: i for i in range(4) if observation.legal_play[i].any()})
        if tracker is None:
            row["public_tower_hp"] = telemetry["tower_hp"]
            row["visible_enemy_deployments"] = telemetry["enemy_plays"]
        try:
            (kind, slot, cell), row["inference_ms"] = self.policy.decide(observation)
        except ValueError as exc:
            row.update(outcome="proposal_rejected", wait_reason=str(exc))
            self.reset_recurrent()
            return
        key = (kind, cards[slot] if slot is not None else None, cell)
        row["decision_event"] = key != self.last_decision
        self.last_decision = key
        self.policy.previous_time = elapsed
        if kind == "WAIT":
            row.update(outcome="diagnostic_wait" if self.shadow else "neural_wait", wait_reason="CR-Bot WAIT")
        else:
            x, y = PHONE.center(*cell)
            decision = dict(card=cards[slot], slot=slot, x=x, y=y, tile=cell, reason="CR-Bot PLAY")
            if self.shadow:
                row.update(outcome="diagnostic_play", diagnostic_decision=decision)
                return
            height, width = img.shape[:2]
            row.update(outcome="proposal", decision=decision, execution_preview=dict(
                status="control_disabled", frame=number, slot=slot, target=placement_target(slot, x, y, width, height),
            ))
