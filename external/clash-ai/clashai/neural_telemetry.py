"""Screen-derived public telemetry for the pinned Hog 2.6 policy."""
from __future__ import annotations

import re
import subprocess
import time

import cv2
import numpy as np

from clashai import battle
from clashai.katacr_hud import merge, overlap
from clashai.neural import DECK, TOWER_LABELS, UNIT_ALIASES, _load_upstream
from clashai.tiles import PHONE

TOWERS = ("own_support_left", "own_king", "own_support_right",
          "enemy_support_left", "enemy_king", "enemy_support_right")
TOWER_TEXT_ROIS = ("player_left_support_health_text", "player_king_health_text", "player_right_support_health_text",
                   "opponent_left_support_health_text", "opponent_king_health_text", "opponent_right_support_health_text")
MAX_HISTORY_GAP = 1.0


def _tracker_arena():
    from cr_bot.features.action_space import ACTION_GRID

    width = PHONE.tw * 18 * 1080 / ACTION_GRID.width
    height = PHONE.th * 32 * 2400 / ACTION_GRID.height
    return (PHONE.x0 * 1080 - ACTION_GRID.x0 * width,
            PHONE.y0 * 2400 - ACTION_GRID.y0 * height, width, height)


class ObservedCountdown:
    """Confirm observed countdowns without supplying predicted timer values."""

    def __init__(self):
        self.anchor = None
        self.pending = None
        self.origin = None
        self.last_change = None

    @staticmethod
    def _consistent(previous, total, elapsed):
        value, timestamp = previous
        delta = elapsed - timestamp
        return 0 < delta <= MAX_HISTORY_GAP and 0 <= value - total <= delta + 1.05

    def _matches_origin(self, total, elapsed):
        if self.origin is None:
            return True
        value, timestamp = self.origin
        return abs((value - total) - (elapsed - timestamp)) <= 1.25

    def choose(self, readings, elapsed):
        """Keep either visible reading when evidence distinguishes it from the other."""
        candidates = {value for value in readings if self._matches_origin(value, elapsed)}
        if self.anchor is not None and 0 < elapsed - self.anchor[1] <= MAX_HISTORY_GAP:
            candidates = {value for value in candidates if self._consistent(self.anchor, value, elapsed)}
        if len(candidates) != 1:
            self.pending = None
            return None
        return next(iter(candidates))

    def observe(self, total, elapsed):
        if not self._matches_origin(total, elapsed):
            self.pending = None
            return False
        if self.anchor is not None and self._consistent(self.anchor, total, elapsed):
            if total != self.anchor[0]:
                self.last_change = elapsed
            elif elapsed - self.last_change > 1.15:
                self.anchor = self.pending = None
                return False
            self.anchor = total, elapsed
            return True

        previous = self.pending
        self.anchor = None
        self.pending = total, elapsed
        if previous is None or not self._consistent(previous, total, elapsed):
            return False
        self.anchor = self.pending
        if self.origin is None:
            self.origin = previous
        self.pending = None
        self.last_change = previous[1] if previous[0] == total else elapsed
        return True


def visible_opening_banner(frame, executable):
    """Recognize the English battle-opening text in its fixed central region."""
    height, width = frame.shape[:2]
    region = frame[round(.421 * height):round(.46 * height), round(.37 * width):round(.63 * width)]
    return _ocr_white_text(region, executable) == "FIGHT!"


def _ocr_white_text(region, executable, psm="7"):
    white = cv2.inRange(region, (204, 204, 204), (255, 255, 255))
    success, png = cv2.imencode(".png", 255 - white)
    if not success:
        return ""
    try:
        result = subprocess.run(
            [str(executable), "stdin", "stdout", "-l", "eng", "--psm", psm],
            input=png.tobytes(), capture_output=True, timeout=1.5, check=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return result.stdout.decode("utf-8", errors="replace").strip()


def _fixed_timer_text(frame, executable):
    height, width = frame.shape[:2]
    region = frame[round(.013 * height):round(.047 * height), round(.83 * width):round(.995 * width)]
    text = _ocr_white_text(region, executable)
    pattern = r"[0-3]:[0-5][0-9]"
    if not re.fullmatch(pattern, text):
        text = _ocr_white_text(region, executable, "8")
    return text if re.fullmatch(pattern, text) else None


def _visible_timer(frame):
    from cr_bot.vision import timer
    from cr_bot.vision.image_utils import _measure_red_ratio

    located = timer._locate_timer(frame)
    expert = timer._normalize_timer_text(timer._read_timer_from_roi(located["timer_frame"]))
    overtime = (_measure_red_ratio(located["timer_box"], False) >= timer.OVERTIME_RED_RATIO_THRESHOLD
                or timer._measure_timer_text_red_ratio(located["timer_frame"]) >= 0.35)
    return located["time"], expert, bool(overtime)


def _visible_elixir(frame):
    from cr_bot.domain.rois import ROIS
    from cr_bot.vision import elixir
    from cr_bot.vision.image_utils import crop

    raw_digit, score = elixir.detect_elixir_digit(crop(frame, ROIS["elixir_digit"]))
    return (int(raw_digit) if raw_digit is not None and score >= 0.65 else None), float(score)


def _verified_bar_elixir(frame, measured):
    """Corroborate the fill using several rows of magenta and empty meter pixels."""
    h, w = frame.shape[:2]
    top, center, bottom = (round(h * y) for y in (.976, battle.ELIXIR_Y, .985))
    strip = frame[top:bottom, round(w * battle.ELIXIR_X[0]):round(w * battle.ELIXIR_X[1])]
    if not strip.size or not top < center < bottom:
        return False
    blue, green, red = strip.transpose(2, 0, 1)
    pink = ((red > 150) & (blue > 125) & (green < 140)).mean(axis=0) >= .6
    empty = ((red < 120) & (blue > 90) & (green < 100)).mean(axis=0) >= .6
    if (pink | empty).mean() < .88 or abs(float(pink.mean()) * 10 - measured) > .5:
        return False
    # Pixels around the fill boundary or segment dividers can be unclassified.
    boundary = round(measured / 10 * len(pink))
    margin = round(.06 * len(pink))
    return (np.count_nonzero(empty[:max(0, boundary - margin)]) < margin
            and np.count_nonzero(pink[boundary + margin:]) < margin)


class AutomaticTelemetry:
    def __init__(self, supplement=None, opening_ocr=None, *, shadow=False):
        _load_upstream()
        from cr_bot.trackers.enemy_cards.tracker import EnemyCardTracker
        from cr_bot.trackers.tower_hp_filter import TowerHPFilter

        self.supplement = supplement
        self.opening_ocr = opening_ocr
        self.tracker_type = EnemyCardTracker
        self.tower_filter_type = TowerHPFilter
        self.tracker_arena = _tracker_arena()
        self.shadow = shadow
        self.reset()

    def reset(self):
        self.tracker = self.tracker_type(debug=False)
        self.clock = ObservedCountdown()
        self.last_frame = None
        self.last_history_frame = None
        self.history_status = "match_opening_not_observed"
        self.kings = [False, False]
        self.hand = None
        self.own_cycle = []
        self.recent_health = {}
        self.tower_filter = self.tower_filter_type() if self.shadow else None
        self.history_gaps = []
        self.barrels = {}
        self.next_projectile_id = -1

    def warmup(self, max_size):
        """Initialize screen readers before the live stream can deliver its first frame."""
        width = round(max_size * 1216 / 2688 / 2) * 2
        if self.supplement is not None:
            self.supplement(np.zeros((max_size, width, 3), dtype=np.uint8), 0)
        frame = np.zeros((2400, 1080, 3), dtype=np.uint8)
        _visible_timer(frame)
        _visible_elixir(frame)
        self._towers(frame, ())
        self.reset()

    def full_elixir_hud(self, img, elapsed):
        """Keep observing during the full-bar message if the timer and arena are visible."""
        anchor = self.clock.anchor
        if self.history_status not in {"screen_since_opening", "partial_after_gap"} or anchor is None or not (
            0 < elapsed - anchor[1] <= MAX_HISTORY_GAP
        ):
            return False
        from cr_bot.vision import timer

        frame = cv2.resize(img, (1080, 2400), interpolation=cv2.INTER_LINEAR)
        digit, _ = _visible_elixir(frame)
        y = round(.984 * frame.shape[0])
        strip = frame[y - 1:y + 2, round(.285 * frame.shape[1]):round(.955 * frame.shape[1])]
        pink = cv2.inRange(strip, (151, 0, 151), (255, 114, 255))
        if digit != 10 or cv2.countNonZero(pink) < .45 * pink.size:
            return False
        original, expert, overtime = _visible_timer(frame)
        seconds = timer.parse_time_left_s(original)
        if seconds != timer.parse_time_left_s(expert) or not 0 < seconds <= (120 if overtime else 180):
            return False
        total = timer.total_remaining_seconds(seconds, overtime)
        return self.clock._matches_origin(total, elapsed) and self.clock._consistent(anchor, total, elapsed)

    def read(self, img, elapsed, cards, ready, units, hud_boxes, next_card, row):
        from cr_bot.domain.game_state import Match
        from cr_bot.vision import timer
        from cr_bot.vision.units import detection_from_dict

        frame = cv2.resize(img, (1080, 2400), interpolation=cv2.INTER_LINEAR)
        visible_units = [unit for unit in units if not unit.coasted and unit.name not in TOWER_LABELS]
        adapted = [self._box(unit, img) for unit in visible_units]
        hud = [self._box(unit, img) for unit in hud_boxes]
        if self.supplement is not None:
            start = time.perf_counter()
            extra = self.supplement(img, row["frame"])
            row["katacr_hud_ms"] = (time.perf_counter() - start) * 1000
            row["katacr_hud"] = [dict(name=unit.name, enemy=unit.enemy, confidence=unit.conf, box=unit.box)
                                  for unit in extra]
            hud.extend(self._box(unit, img) for unit in extra)
        hud = self._merge_hud(hud)
        barrels = self._track_barrels(hud, elapsed)
        if barrels:
            paired = [(unit, box) for unit, box in zip(visible_units, adapted, strict=True)
                      if box["class_name"] not in {"goblin-barrel", "heal-spirit"}
                      or not any(overlap(self._bounds(box), self._bounds(barrel)) >= .5 for barrel in barrels)]
            row["projectile_overlaps_excluded"] = len(adapted) - len(paired)
            visible_units = [unit for unit, _ in paired]
            adapted = [box for _, box in paired]
        original, expert_text, overtime = _visible_timer(frame)
        readings = [int(timer.parse_time_left_s(text)) for text in (original, expert_text)]
        totals = {timer.total_remaining_seconds(seconds, overtime): seconds for seconds in readings
                  if 0 < seconds <= (120 if overtime else 180)}
        digit, score = _visible_elixir(frame)
        bar_verified = digit is None and _verified_bar_elixir(frame, row["elixir"])
        tower_hp, active, tower_details = self._towers(frame, hud)
        health = self._health(frame, adapted, hud)
        row.update(raw_timer=original, expert_timer=expert_text, raw_overtime=overtime,
                   timer_candidates_s=sorted(totals.values()),
                   raw_elixir_digit=digit, raw_elixir_digit_score=float(score),
                   own_elixir_source="verified_meter" if bar_verified else "digit_checked_bar" if digit is not None else None,
                   public_time_left_s=None, public_phase=None,
                   public_tower_hp=tower_hp, tower_ocr=tower_details, king_active=active,
                   unit_hp_fraction=health, public_history_status=self.history_status,
                   observed_own_cycle=list(self.own_cycle),
                   missing_support_hp=[TOWERS[i] for i in (0, 2, 3, 5) if tower_hp[i] is None],
                   missing_active_king_hp=[TOWERS[i] for enabled, i in zip(active, (1, 4), strict=True)
                                           if enabled and tower_hp[i] is None],
                   units_without_visual_hp=[str(box["track_id"]) for box in adapted
                                            if str(box["track_id"]) not in health])
        if (self.history_status in {"screen_since_opening", "partial_after_gap"} and self.last_frame is not None
                and not 0 < elapsed - self.last_frame <= MAX_HISTORY_GAP):
            self.history_status = "public_frame_gap"
            self.hand = None
        self.last_frame = elapsed
        if (self.history_status in {"screen_since_opening", "partial_after_gap"} and self.last_history_frame is not None
                and elapsed - self.last_history_frame > MAX_HISTORY_GAP):
            self.history_status = "public_timer_gap"
        row["public_history_status"] = self.history_status
        total = self.clock.choose(totals, elapsed)
        if (total is None and self.opening_ocr is not None and not overtime
                and self.history_status != "match_opening_not_observed" and self.clock.origin is not None):
            fixed = _fixed_timer_text(img, self.opening_ocr)
            row["fixed_timer"] = fixed
            seconds = int(timer.parse_time_left_s(fixed))
            if 0 < seconds <= 180:
                candidate = timer.total_remaining_seconds(seconds, False)
                # When a second, localized reader corroborates one of the disputed readings.
                available = {**totals, candidate: seconds}
                total = self.clock.choose([candidate] if candidate in totals else available, elapsed)
                if total is not None:
                    totals = available
        if total is None:
            label = "conflicting readings or insufficient clock evidence" if totals else "no valid visible countdown"
            raise ValueError(f"timer: {label}")
        if not self.clock.observe(total, elapsed):
            raise ValueError("timer: countdown awaits consistent visible readings")
        seconds = totals[total]
        phase = "triple_elixir" if overtime and seconds <= 60 else "overtime" if overtime else (
            "double_elixir" if seconds <= 60 else "regulation")
        row.update(public_time_left_s=seconds, public_phase=phase)

        clocks = [box for box in hud if box["class_name"] == "clock"]
        uncertain_clock = any(box["class_name"] == "clock-unknown" for box in hud)
        if (self.history_status == "match_opening_not_observed" and not overtime
                and not adapted and not barrels and not clocks and not uncertain_clock):
            banner = (self.opening_ocr is not None and 174 <= seconds < 180
                      and visible_opening_banner(img, self.opening_ocr))
            if seconds == 180 or banner:
                self.tracker.start_match(seconds, total, now_s=elapsed)
                self.history_status = "screen_since_opening"
                row["public_opening_evidence"] = "fight_banner" if banner else "timer_3_00"
        if self.history_status in {"public_frame_gap", "public_timer_gap"}:
            self.history_gaps.append([self.last_history_frame, elapsed, self.history_status])
            self.history_status = "partial_after_gap"
        if self.history_status != "match_opening_not_observed":
            matches = [Match(detection_from_dict(box), None) for box in adapted]
            matches.extend(Match(detection_from_dict(box), None) for box in barrels)
            self.tracker.update(total, matches, clock_boxes=clocks, now_s=elapsed, frame=frame,
                                arena_px=self.tracker_arena)
            self.last_history_frame = elapsed
        events = [[event.time_left_s, event.card] for event in self.tracker.detected_card_plays
                  if event.discard_reason is None]
        self._cycle(cards, next_card, elapsed)
        row.update(public_history_status=self.history_status, visible_enemy_deployments=events,
                   enemy_deployment_clock="total_remaining_including_overtime",
                   enemy_elixir_estimate=self.tracker.elixir_enemy_est,
                   public_history_gaps=list(self.history_gaps), observed_own_cycle=list(self.own_cycle),
                   barrel_tracks=[dict(track_id=box["track_id"], center=[box["center_x"], box["center_y"]])
                                  for box in barrels],
                   visible_enemy_event_details=[dict(card=event.card, time_s=event.video_time_s, cell=event.cell,
                                                     time_left_s=event.time_left_s)
                                                for event in self.tracker.detected_card_plays
                                                if event.discard_reason is None])
        if self.shadow:
            filtered = self.tower_filter.update(dict(zip(TOWERS, tower_hp, strict=True)))
            row["shadow_tower_hp_estimates"] = {name: filtered[name] for name, value in zip(TOWERS, tower_hp, strict=True)
                                                if value is None}
            tower_hp = [filtered[name] if value is None else value
                        for name, value in zip(TOWERS, tower_hp, strict=True)]
            carried = self._carry_health(adapted, health, elapsed)
            row["shadow_unit_last_seen_hp"] = carried
            row["shadow_unit_upstream_defaults"] = sorted(set(row["units_without_visual_hp"]) - carried.keys())
            row["shadow_elixir_source"] = "visible_bar_only" if digit is None else "digit_checked_bar"
            health = {**health, **{key: sample["value"] for key, sample in carried.items()}}
        elif digit is None and not bar_verified:
            raise ValueError("elixir: visible digit unreadable")
        if self.history_status == "match_opening_not_observed" or (
                not self.shadow and self.history_status != "screen_since_opening"):
            raise ValueError(f"public deployments: {self.history_status}")
        return dict(hand=cards, ready=ready, elixir_display=digit, elixir_bar_verified=bar_verified, next_card=next_card,
                    time_left=seconds, phase=phase, tower_hp=tower_hp,
                    king_active=active, unit_hp_fraction=health, visible_units=visible_units), self.tracker

    @staticmethod
    def _bounds(box):
        return [box[key] for key in ("x1", "y1", "x2", "y2")]

    @classmethod
    def _merge_hud(cls, hud):
        rows = [(box["class_name"], int(box["team"] == "enemy"), box["confidence"], cls._bounds(box)) for box in hud]
        return [dict(class_name=name, team="enemy" if side else "ally", confidence=confidence,
                     x1=coords[0], y1=coords[1], x2=coords[2], y2=coords[3],
                     center_x=(coords[0] + coords[2])/2, center_y=(coords[1] + coords[3])/2, track_id=None)
                for name, side, confidence, coords in merge(rows)]

    def _track_barrels(self, hud, elapsed):
        """Associate actual airborne sightings for the upstream spell tracker."""
        observations = []
        for team in ("ally", "enemy"):
            candidates = [box for box in hud if box["class_name"] == "goblin-barrel"
                          and box["team"] == team and box["confidence"] >= .7]
            if len(candidates) != 1:
                if candidates:
                    self.barrels.pop(team, None)
                continue
            box = candidates[0]
            x, y = box["center_x"], box["center_y"]
            previous = self.barrels.get(team)
            if (previous and 0 < elapsed - previous[0] <= .55 and abs(x - previous[1]) <= 175
                    and 15 <= (y - previous[2]) * (1 if team == "enemy" else -1) <= 460):
                track_id = previous[3]
            else:
                track_id = self.next_projectile_id
                self.next_projectile_id -= 1
            self.barrels[team] = (elapsed, x, y, track_id)
            observations.append(dict(box, track_id=track_id))
        return observations

    def _carry_health(self, units, measured, elapsed):
        carried, recent = {}, {}
        for unit in units:
            track = str(unit["track_id"])
            if unit["track_id"] is None:
                continue
            identity = (unit["class_name"], unit["team"])
            previous = self.recent_health.get(track)
            if track in measured:
                recent[track] = (identity, measured[track], elapsed)
            elif previous and previous[0] == identity and 0 < elapsed - previous[2] <= .55:
                recent[track] = previous
                carried[track] = {"value": previous[1], "measured_at_s": previous[2]}
        self.recent_health = recent
        return carried

    def _cycle(self, cards, next_card, elapsed):
        if len(set(cards)) != 4 or any(card not in DECK for card in cards) or next_card not in DECK or next_card in cards:
            self.hand = None
            return
        if self.hand is not None:
            previous, preview = self.hand
            changed = [i for i in range(4) if previous[i] != cards[i]]
            if len(changed) == 1 and cards[changed[0]] == preview:
                self.own_cycle.append([elapsed, previous[changed[0]], preview])
        self.hand = cards, next_card

    @staticmethod
    def _box(unit, img):
        h, w = img.shape[:2]
        x1, y1, x2, y2 = unit.box
        x1, x2 = [min(1080, max(0, round(x * 1080 / w))) for x in (x1, x2)]
        y1, y2 = [min(2400, max(0, round(y * 2400 / h))) for y in (y1, y2)]
        return dict(x1=x1, y1=y1, x2=x2, y2=y2, center_x=(x1+x2)/2, center_y=(y1+y2)/2,
                    track_id=unit.track_id if unit.track_id >= 0 else None,
                    team="enemy" if unit.enemy else "ally", confidence=unit.conf,
                    class_name=UNIT_ALIASES.get(unit.name, unit.name))

    @staticmethod
    def _health(frame, units, hud):
        from cr_bot.vision.health import estimate_health
        from cr_bot.vision.units import match_troops_to_bars, pair_score

        bars = [box for box in hud if box["class_name"] == "bar"
                and box["x2"] - box["x1"] >= 6 and box["y2"] - box["y1"] >= 9]
        measured = []
        for bar in bars:
            try:
                estimate_health(frame, [bar])
            except cv2.error:
                continue
            if bar["estimated_hp"] > 0:
                # Don't let an unreadable or ambiguous bar consume a troop association.
                candidates = sorted(score for unit in units if (score := pair_score(unit, bar)) is not None)
                if candidates and (len(candidates) == 1 or candidates[1] - candidates[0] > 15):
                    measured.append(bar)
        return {str(match["troop"]["track_id"]): match["bar"]["estimated_hp"]
                for match in match_troops_to_bars(units, measured)
                if match["troop"]["track_id"] is not None and match["bar"] is not None
                and match["bar"]["estimated_hp"] > 0}

    def _towers(self, frame, hud):
        from cr_bot.domain.rois import ROIS
        from cr_bot.vision.image_utils import crop, detect_if_king_tower_activated
        from cr_bot.vision.tower_hp_ocr import get_tower_hp_ocr

        visible = detect_if_king_tower_activated(frame)
        bar_crops = {name: self._tower_bar_crop(frame, hud, name, ROIS[roi])
                     for name, roi in zip(TOWERS, TOWER_TEXT_ROIS, strict=True)}
        for i, side in enumerate(("own", "enemy")):
            self.kings[i] |= visible[f"{side}_king_activated"] or bar_crops[f"{side}_king"] is not None
        occluded = any(box["class_name"] == "emote" and box["center_y"] > 1000 for box in hud)
        images = {}
        sources = {}
        for name, roi in zip(TOWERS, TOWER_TEXT_ROIS, strict=True):
            if (occluded and name.startswith("own_")) or (name == "own_king" and not self.kings[0]) or (
                    name == "enemy_king" and not self.kings[1]):
                continue
            bar_image = bar_crops[name]
            images[name] = bar_image if bar_image is not None else crop(frame, ROIS[roi])
            sources[name] = "detected_bar" if bar_image is not None else "fixed_roi"
        readings = get_tower_hp_ocr().predict_batch(images)
        # A visible fixed ROI can still be readable when a detector crop cuts off a digit.
        fallback_images = {name: crop(frame, ROIS[roi]) for name, roi in zip(TOWERS, TOWER_TEXT_ROIS, strict=True)
                           if sources.get(name) == "detected_bar" and readings[name].value is None}
        for name, reading in get_tower_hp_ocr().predict_batch(fallback_images).items():
            if reading.value is not None:
                readings[name] = reading
                sources[name] = "fixed_roi_recovery"
        return ([readings[name].value if name in readings else None for name in TOWERS], list(self.kings),
                {name: dict(value=item.value, text=item.text, confidence=item.char_confidence,
                            readable=item.readable_prob, rejection=item.rejected_reason, source=sources[name])
                 for name, item in readings.items()})

    @staticmethod
    def _tower_bar_crop(frame, hud, name, roi):
        king = name.endswith("king")
        enemy = name.startswith("enemy_")
        target_x, target_y, width, height = roi
        label = "king-tower-bar" if king else "tower-bar"
        matches = [box for box in hud if box["class_name"] == label
                   and box["team"] == ("enemy" if enemy else "ally")
                   and box["confidence"] >= .65
                   and abs(box["center_x"] - target_x - width / 2) < 65
                   and abs(box["center_y"] - target_y - height / 2) < 130
                   and box["x2"] - box["x1"] >= 80
                   and box["y2"] - box["y1"] >= 20]
        if len(matches) != 1:
            return None
        bar = matches[0]
        image = frame[bar["y1"]:bar["y2"], bar["x1"]:bar["x2"]]
        height, width = image.shape[:2]
        # Use the text subregion of CR-Bot's detected-bar crop, excluding the level badge.
        left = .4 if king else .22 if enemy else .28
        top, bottom = (3, int(.6 * height)) if enemy else (int(.2 * height), height)
        return image[top:bottom, int(left * width):int(.78 * width)]
