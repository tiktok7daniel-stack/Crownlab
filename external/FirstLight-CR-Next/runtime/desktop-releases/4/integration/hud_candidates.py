"""Conservative consistency checks for unverified recorded HUD readings."""
from collections import Counter
import math
import re


def scaled_hud_roi(rect, width, height):
    x, y, w, h = rect
    x0 = max(0, round(x * width / 1080))
    y0 = max(0, round(y * height / 2400))
    x1 = min(width, round((x + w) * width / 1080))
    y1 = min(height, round((y + h) * height / 2400))
    return x0, y0, x1 - x0, y1 - y0


def reconcile_card(adaptive, reference):
    candidate = {**adaptive, "reference_candidate": reference}
    if adaptive["passes_confidence_filter"] and reference["passes_confidence_filter"]:
        if adaptive["name"] != reference["name"]:
            candidate.update(passes_confidence_filter=False, rejected_reason="crop_disagreement")
        return candidate
    if reference["passes_confidence_filter"]:
        return {**reference, "adaptive_candidate": adaptive, "crop_source": "scaled_reference"}
    return candidate


def timer_seconds(text):
    if not isinstance(text, str) or not re.fullmatch(r"[0-5]:[0-5][0-9]", text):
        return None
    minutes, seconds = map(int, text.split(":"))
    return minutes * 60 + seconds


def review_sequence(frames, *, active_range=None, timer_at_start=None):
    """Attach consistency flags while retaining raw OCR for review."""
    times = [frame["time_seconds"] for frame in frames]
    clocks = [timer_seconds(frame["timer_raw"]) for frame in frames]
    visible = [
        (active_range is None or active_range[0] <= time <= active_range[1])
        and all(any(key.startswith(side) for key in frame["hp_anchor_rois"])
                for side in ("own_", "enemy_"))
        for frame, time in zip(frames, times)
    ]

    def neighbors(index):
        return [other for other in (index - 1, index + 1)
                if 0 <= other < len(frames) and visible[other]
                and 0 < abs(times[index] - times[other]) <= 1.5]

    for index, frame in enumerate(frames):
        nearby = neighbors(index)
        clock = clocks[index]
        reason = None
        if not visible[index]:
            reason = "outside_active_range_or_missing_tower_sides"
        elif clock is None:
            reason = "unreadable_timer"
        elif timer_at_start is not None and abs(
            clock - (timer_at_start - (times[index] - active_range[0]))
        ) > 2:
            reason = "inconsistent_with_annotated_clock"
        elif not any(clocks[other] is not None and
                     abs((clock - clocks[other]) - (times[other] - times[index])) <= 1.1
                     for other in nearby):
            reason = "no_consistent_neighboring_clock"
        frame["timer_candidate"] = frame["timer_raw"] if reason is None else None
        frame["timer_rejected_reason"] = reason
        frame["battle_hud_candidate"] = reason is None

    raw_hp = [{key: value["value"] for key, value in frame["tower_hp_candidates"].items()}
              for frame in frames]
    for index, frame in enumerate(frames):
        active = frame["battle_hud_candidate"]
        nearby = neighbors(index)
        for key, value in frame["tower_hp_candidates"].items():
            hp = raw_hp[index][key]
            if hp is None:
                continue
            value["raw_value"] = hp
            if type(hp) not in (int, float) or not math.isfinite(hp) or hp <= 0:
                value.update(value=None, rejected_reason="invalid_hp")
            elif not active or not any(frames[other]["battle_hud_candidate"]
                                      and raw_hp[other].get(key) == hp for other in nearby):
                value.update(value=None, rejected_reason="hp_without_adjacent_confirmation")

        cards = [*frame["hand_candidates"], frame["next_candidate"]]
        counts = Counter(card["name"] for card in cards if card["passes_confidence_filter"])
        for card in cards:
            if card["passes_confidence_filter"] and (not active or counts[card["name"]] > 1):
                card.update(passes_confidence_filter=False,
                            rejected_reason="duplicate_card" if active else "unconfirmed_battle_hud")
