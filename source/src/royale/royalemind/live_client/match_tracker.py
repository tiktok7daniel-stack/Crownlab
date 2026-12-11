"""The live match tracker: a small, throttled summary of what LarryZero's player knows of the match, for the app.

During a battle the Play screen and the mini panel show the enemy's elixir, its cards (seen, in hand now, the
cycle queue) and both sides' evolution progress. Everything here is read from state the client already keeps
for the network; nothing new is read from the game:

- **Enemy elixir** is the enemy view's count (``enemy_view.EnemyView.elixir``, training's rules: the start, the
  regeneration, less each play shown). It is an estimate: the enemy's real elixir is never read.
- **Enemy cards** are the cards the screen has shown (``EnemyView.seen``, in the order seen, at most 8) and
  training's cycle rule on the last plays (``src/clash_royale_rl/modern/features_v2.py``, ``cycle``): the last 4
  plays are the queue, the oldest first back in hand; a seen card not among them is in hand. Before the 4th play
  the queue's front holds cards never shown (unknown, ``None``). A play whose card is not shown yet (a tunnel)
  holds a queue place with no name, and makes the hand ``doubt``-ful. Champions leave the live game's cycle while
  their unit lives; the rule (as training) does not know that, so it is an estimate too.
- **Evolution progress**: LarryZero's own from the game's memory (``evolution_progress`` against each evo card's
  need, exact); the enemy's from the diamonds the screen showed (``EnemyView.evolution``, known only once a card
  was seen played evolved, with the default fallbacks).

Card names are as the game spells them (``deck_catalog.PLAYER_NAMES``: "BarbLog" -> "Barbarian Barrel",
"MiniPekka" -> "Mini P.E.K.K.A"), which the app's card pictures are named by.
"""
from __future__ import annotations

import re
import time
from typing import Any, Iterable, Mapping, Sequence

from .deck_catalog import PLAYER_NAMES

MIN_INTERVAL_S = .25   # at most 4 updates a second
HAND, QUEUE, DECK = 4, 4, 8


def display_name(row: str | None) -> str | None:
    """A data row name as the game shows it (form suffixes dropped): "Archer_EV1" -> "Archers"."""
    if not row:
        return None
    base = re.sub(r"_(EV\d+|hero)$", "", str(row))
    return PLAYER_NAMES.get(base) or re.sub(r"([a-z])([A-Z])", r"\1 \2", base)


def card_form(row: str | None) -> str | None:
    """'hero' or 'evo' when a data row carries a Hero/Evo suffix, else None."""
    if not row:
        return None
    text = str(row)
    if text.endswith("_hero"):
        return "hero"
    if re.search(r"_EV\d+$", text):
        return "evo"
    return None


def enemy_cycle(seen: Sequence[str], plays: Sequence[str | None]) -> dict[str, Any]:
    """Training's cycle rule. ``seen``: the enemy cards shown, in order; ``plays``: the enemy's plays' deck cards,
    newest first (None: card not shown yet). Returns ``hand`` (4, None unknown), ``next`` (4, the next back in
    hand first, None unknown) and ``doubt`` (a play in the queue whose card is not shown yet)."""
    queue = list(plays[:QUEUE])
    named: list[str | None] = []
    newer: set[str] = set()
    for card in queue:                      # newest first; a card's newest place counts (features_v2.cycle)
        named.append(None if card is not None and card in newer else card)
        if card is not None:
            newer.add(card)
    # Oldest of the last 4 comes back first; before the 4th play the front holds cards never played.
    nxt: list[str | None] = [None] * (QUEUE - len(queue)) + list(reversed(named))
    hand = [c for c in seen if c not in newer][:HAND]
    return dict(hand=hand + [None] * (HAND - len(hand)), next=nxt, doubt=any(c is None for c in queue))


def build(view: Any, own: Sequence[Sequence[Any]] | None, tick: int | None = None) -> dict[str, Any] | None:
    """The tracker payload from an ``EnemyView`` and LarryZero's own deck ``own`` = (row names, slot kinds
    (0 normal, 1 evo, 2 hero), evolution needs, evolution progress), all per deck slot; None without a view."""
    if view is None:
        return None
    scale = getattr(view, 'scale', 10000) or 10000
    top = getattr(view, 'max_elixir', 10)
    elixir = max(0., min(float(top), view.elixir.count.elixir / scale))
    seen = list(view.seen)[:DECK]
    plays = [p.card_name if p.card_shown else None for p in reversed(view.placed)]
    # Compare by the card as the game names it, so an evolved play ("Knight_EV1") is the same card as the one seen
    # ("Knight"); otherwise a hand slot stays unknown after all 8 cards were shown.
    name = display_name
    seen_names = list(dict.fromkeys(n for n in (name(c) for c in seen) if n))
    cyc = enemy_cycle(seen_names, [name(c) for c in plays])
    own_evo = []
    if own is not None:
        rows, slots, needs, progress = own
        for row, slot, need, done in zip(rows, slots, needs, progress):
            if slot == 1 and need and need > 0:
                own_evo.append(dict(name=name(row), progress=max(0, min(int(done), int(need))), need=int(need)))
    enemy_evo = []
    enemy_forms: dict[str, str] = {}
    for row in (*seen, *plays):
        form = card_form(row)
        label = name(row)
        if form and label and (label not in enemy_forms or form == 'hero'):
            enemy_forms[label] = form
    for card in seen:
        marked = view.evolution.get(card)
        if marked and marked[1] > 0:
            label = name(card)
            enemy_evo.append(dict(name=label, progress=max(0, min(int(marked[0]), int(marked[1]))), need=int(marked[1])))
            if label and label not in enemy_forms:
                enemy_forms[label] = 'evo'
    return dict(
        tick=int(view.tick if tick is None else tick),
        enemyElixir=round(elixir, 1),
        enemyPlays=int(view.placed_count),
        deck=[name(c) for c in seen] + [None] * (DECK - len(seen)),
        hand=list(cyc['hand']),
        next=list(cyc['next']),
        doubt=cyc['doubt'],
        ownEvo=own_evo,
        enemyEvo=enemy_evo,
        enemyForms=enemy_forms,
    )


def from_encoder(encoder: Any) -> dict[str, Any] | None:
    """The payload from a live ``memory_policy.Encoder`` (its enemy feed and the own deck it last encoded); None
    before the first encode of a match or on any fault (display only: it never stops play)."""
    try:
        feed = getattr(encoder, 'feed', None)
        if feed is None:
            return None
        return build(feed.view, getattr(encoder, 'tracker_own', None))
    except Exception:
        return None


class Throttle:
    """At most one new payload every ``interval`` seconds. ``update`` returns the payload to publish now: the new
    one when due, else the last one published (None until the first)."""

    def __init__(self, interval: float = MIN_INTERVAL_S, clock=time.monotonic):
        self.interval, self.clock = interval, clock
        self.at = float('-inf')
        self.last: dict[str, Any] | None = None

    def update(self, make) -> dict[str, Any] | None:
        now = self.clock()
        if now - self.at >= self.interval:
            self.at = now
            self.last = make()
        return self.last

    def clear(self) -> None:
        self.at = float('-inf')
        self.last = None
