"""Narrow placement guards for known policy near-miss geometry (retirable once trained out).

G-916 (Inferno Tower vs col-3 X-Bow):
  Against an enemy X-Bow placed one column inward from the bridge (col 3 / col 14, y=19500),
  the policy's default anti-X-Bow tile (12, 1) / (12, 16) is 7,280 gu center-to-center —
  80 gu outside Inferno Tower's 7,200 gu reach against X-Bow, so the Inferno stands idle.
  When the decided Inferno Tower tile lands in the near-miss band (7,200 < d <= 8,300 gu)
  from a live enemy X-Bow, move it to the nearest legal tile within 7,200 gu.
"""
from __future__ import annotations

import math
from typing import Any

from .memory_policy import Encoder

INFERNO_TOWER_CARD_IDS = frozenset({27000003, 13000099, 203000082})
XBOW_ENTITY_NAMES = frozenset({'Xbow', 'Xbow_EV1', 'Xbow_hero'})
INFERNO_XBOW_RANGE_GU = 7200.0
INFERNO_XBOW_NEAR_MISS_MAX_GU = 8300.0
ROWS, COLS = 32, 18
TILES = ROWS * COLS


def _tile_center(row: int, col: int) -> tuple[float, float]:
    return (col * 1000.0 + 500.0, row * 1000.0 + 500.0)


def _played_card_id(snapshot: dict[str, Any], slot: int) -> int | None:
    hand = snapshot.get('hand_slots')
    deck = snapshot.get('deck')
    if not isinstance(hand, (list, tuple)) or not isinstance(deck, (list, tuple)):
        return None
    if not (0 <= slot < len(hand)):
        return None
    deck_idx = hand[slot]
    if type(deck_idx) is not int or not (0 <= deck_idx < len(deck)):
        return None
    entry = deck[deck_idx]
    return entry.get('card_id') if isinstance(entry, dict) else None


def _live_enemy_xbows(snapshot: dict[str, Any]) -> list[tuple[float, float]]:
    own = snapshot.get('own')
    if own not in (0, 1):
        return []
    out: list[tuple[float, float]] = []
    for unit in snapshot.get('entities') or ():
        if not isinstance(unit, dict):
            continue
        if unit.get('owner') == own:
            continue
        if unit.get('name') not in XBOW_ENTITY_NAMES:
            continue
        if (unit.get('hp') or 0) <= 0 or unit.get('waiting'):
            continue
        if unit.get('x') is None or unit.get('y') is None:
            continue
        x, y = Encoder.canonical(unit, own)
        out.append((float(x), float(y)))
    return out


def guard_inferno_xbow(
    snapshot: dict[str, Any],
    mask: Any,
    decision: dict[str, Any],
    *,
    policy_action: int | None = None,
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """Return ``(decision, guard_event)`` — unchanged with ``None`` unless the G-916 guard fires."""
    if not isinstance(decision, dict) or decision.get('kind') != 'PLAY':
        return decision, None
    slot = decision.get('slot')
    row = decision.get('row')
    col = decision.get('col')
    if type(slot) is not int or type(row) is not int or type(col) is not int:
        return decision, None
    if not (0 <= slot < 4 and 0 <= row < ROWS and 0 <= col < COLS):
        return decision, None
    if _played_card_id(snapshot, slot) not in INFERNO_TOWER_CARD_IDS:
        return decision, None

    xbows = _live_enemy_xbows(snapshot)
    if not xbows:
        return decision, None

    ix, iy = _tile_center(row, col)
    target_xbow, d_before = min(
        ((xb, math.hypot(ix - xb[0], iy - xb[1])) for xb in xbows),
        key=lambda item: item[1],
    )
    if d_before <= INFERNO_XBOW_RANGE_GU or d_before > INFERNO_XBOW_NEAR_MISS_MAX_GU:
        return decision, None

    base = 1 + slot * TILES
    try:
        mask_len = len(mask)
    except TypeError:
        return decision, None
    if mask_len < base + TILES:
        return decision, None

    xx, xy = target_xbow
    best: tuple[int, float, int, int] | None = None  # (tile_dist_sq, d_after, r, c)
    for r in range(ROWS):
        cy = r * 1000.0 + 500.0
        dy = cy - xy
        if abs(dy) > INFERNO_XBOW_RANGE_GU:
            continue
        row_off = base + r * COLS
        for c in range(COLS):
            if not mask[row_off + c]:
                continue
            cx = c * 1000.0 + 500.0
            d_after = math.hypot(cx - xx, dy)
            if d_after > INFERNO_XBOW_RANGE_GU:
                continue
            tile_dist_sq = (r - row) * (r - row) + (c - col) * (c - col)
            cand = (tile_dist_sq, d_after, r, c)
            if best is None or cand < best:
                best = cand

    if best is None:
        return decision, None

    _, d_after, new_row, new_col = best
    new_action = base + new_row * COLS + new_col
    if new_action == decision.get('flat_action'):
        return decision, None

    updated = dict(
        decision,
        flat_action=new_action,
        row=new_row,
        col=new_col,
        policy_action=decision.get('flat_action') if policy_action is None else policy_action,
        placement_guard='inferno_xbow',
    )
    updated['policy_log_probability'] = updated.pop('log_probability', updated.get('policy_log_probability'))
    event = {
        'guard': 'inferno_xbow',
        'from': [row, col],
        'to': [new_row, new_col],
        'd_before': round(d_before, 1),
        'd_after': round(d_after, 1),
    }
    return updated, event
