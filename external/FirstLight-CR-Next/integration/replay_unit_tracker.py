"""Units followed across looks, ported from CoC_Bot src/royale/unit_tracker.py (d5d90d2).

Kept: one constant-speed Kalman filter per track in tiles (x, y, vx, vy), sure detections matched
before doubtful ones (ByteTrack), a penalty for another name or side, side voted over the track's
life (where it was born counts, a sure read such as the badge colour wins, three of them lock it), tracks dropped 1 s after they
were last seen, a track confirmed after 2 sightings, tower decorations (never moving, on a tower)
dropped and remembered. Left out: spell-landing prediction and the path walking (they need the
CoC_Bot brain's card table).

Matching uses scipy's Hungarian assignment when scipy is installed and a greedy nearest-first
assignment otherwise (the lab venv has no scipy). Tiles: x 0-18 from the left, y 0-32 from our
back line (our half y <= 15), the own frame of PR #5.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

RIVER_Y = 15
SPAWN_ANYWHERE = {"goblin", "miner", "skeleton", "royal_recruit", "goblin_drill", "phoenix_egg", "bat",
                  "fire_spirit", "ice_spirit", "electro_spirit", "heal_spirit", "spear_goblin"}
BIRTH_WEIGHT = 2.0
MAX_SPEED = 3.5            # tiles / s, CoC_Bot's default when the card is unknown


@dataclass(frozen=True)
class Det:
    name: str
    x: float               # tiles, the unit's feet
    y: float
    conf: float
    side: str | None = None        # "own" / "enemy" from the side classifier
    side_conf: float = 0.5
    on_tower: bool = False
    box: tuple | None = None


class Track:
    def __init__(self, d: Det, t: float, ident: int):
        self.id = ident
        self.s = np.array([d.x, d.y, 0.0, 0.0])
        self.P = np.diag([0.35 ** 2, 0.35 ** 2, 1.5 ** 2, 1.5 ** 2])
        self.t = self.born = self.seen = t
        self.hits, self.miss = 1, 0
        self.names = {d.name: float(d.conf)}
        self.side_v = {"own": 0.0, "enemy": 0.0}
        self.side_v["own" if d.y <= RIVER_Y else "enemy"] += BIRTH_WEIGHT if d.name not in SPAWN_ANYWHERE else 0.3
        self.locked_votes = 0
        self.sure_side: str | None = None      # the last side read from a sure source (badge colour)
        self._vote(d)
        self.conf = float(d.conf)
        self.box = d.box
        self.x0, self.y0 = d.x, d.y
        self.on_tower = d.on_tower
        self.max_move = 0.0

    @property
    def name(self) -> str:
        return max(self.names, key=self.names.get)

    @property
    def side(self) -> str:
        if abs(self.locked_votes) >= 3:
            return "own" if self.locked_votes > 0 else "enemy"
        if self.sure_side is not None:
            return self.sure_side
        return "own" if self.side_v["own"] > self.side_v["enemy"] else "enemy"

    def side_sure(self) -> float:
        if self.sure_side is not None:
            return 1.0
        a, e = self.side_v["own"], self.side_v["enemy"]
        return abs(a - e) / max(1e-6, a + e)

    def locked(self) -> bool:
        return abs(self.locked_votes) >= 3

    def confirmed(self) -> bool:
        return self.hits >= 2 or (self.conf >= 0.75 and not self.on_tower)

    def _vote(self, d: Det) -> None:
        if d.side in ("own", "enemy"):
            self.side_v[d.side] += float(d.side_conf)
            if d.side_conf >= 0.9:
                self.sure_side = d.side
                self.locked_votes = max(-4, min(4, self.locked_votes + (1 if d.side == "own" else -1)))

    def junk(self, now: float) -> bool:
        return self.on_tower and now - self.born >= 0.8 and self.max_move < 0.6

    def at(self, t: float) -> tuple[float, float]:
        dt = max(0.0, t - self.t)
        return float(self.s[0] + self.s[2] * dt), float(self.s[1] + self.s[3] * dt)

    def predict(self, t: float, q: float = 2.0) -> None:
        dt = max(0.0, t - self.t)
        if dt <= 0:
            return
        F = np.array([[1, 0, dt, 0], [0, 1, 0, dt], [0, 0, 1, 0], [0, 0, 0, 1]], float)
        G = np.array([[dt * dt / 2, 0], [0, dt * dt / 2], [dt, 0], [0, dt]])
        self.s = F @ self.s
        self.P = F @ self.P @ F.T + G @ (np.eye(2) * q * q) @ G.T
        self.t = t

    def update(self, d: Det, r: float = 0.35) -> None:
        H = np.array([[1, 0, 0, 0], [0, 1, 0, 0]], float)
        z = np.array([d.x, d.y])
        S = H @ self.P @ H.T + np.eye(2) * r * r
        K = self.P @ H.T @ np.linalg.inv(S)
        self.s = self.s + K @ (z - H @ self.s)
        self.P = (np.eye(4) - K @ H) @ self.P
        sp = math.hypot(self.s[2], self.s[3])
        if sp > MAX_SPEED:
            self.s[2:] *= MAX_SPEED / sp
        self.hits += 1
        self.miss = 0
        self.seen = self.t
        self.names[d.name] = self.names.get(d.name, 0.0) + float(d.conf)
        self._vote(d)
        self.on_tower = d.on_tower
        self.max_move = max(self.max_move, math.hypot(d.x - self.x0, d.y - self.y0))
        self.conf = 0.7 * self.conf + 0.3 * float(d.conf)
        self.box = d.box or self.box

    def as_dict(self, now: float) -> dict:
        x, y = self.at(now)
        return {"id": self.id, "name": self.name, "side": self.side, "x": round(x, 2), "y": round(y, 2),
                "vx": round(float(self.s[2]), 2), "vy": round(float(self.s[3]), 2), "conf": round(self.conf, 3),
                "side_sure": round(self.side_sure(), 2), "locked": self.locked(), "hits": self.hits,
                "ghost": self.miss > 0, "age_ms": round(max(0.0, now - self.seen) * 1000)}


def _assign(C: np.ndarray) -> list[tuple[int, int]]:
    try:
        from scipy.optimize import linear_sum_assignment

        rows, cols = linear_sum_assignment(C)
        return list(zip(rows.tolist(), cols.tolist()))
    except ImportError:
        pairs, used_r, used_c = [], set(), set()
        for flat in np.argsort(C, axis=None):
            r, c = divmod(int(flat), C.shape[1])
            if r in used_r or c in used_c:
                continue
            pairs.append((r, c))
            used_r.add(r)
            used_c.add(c)
        return pairs


class UnitTracker:
    HIGH = 0.5
    GATE = 2.2
    NAME_PEN = 0.9
    KEEP = 1.0
    GHOST = 0.35

    def __init__(self) -> None:
        self.tracks: list[Track] = []
        self._next_id = 0
        self.t = -math.inf
        self.junk_spots: list[tuple[str, float, float]] = []

    def reset(self) -> None:
        self.__init__()

    def update(self, dets: list[Det], t: float) -> list[Track | None]:
        """One look taken at monotonic time ``t`` -> the track of every detection (None = not followed)."""
        if not math.isfinite(t) or t <= self.t:
            return [None] * len(dets)
        self.t = t
        self.tracks = [tr for tr in self.tracks if t - tr.seen <= self.KEEP]
        for tr in self.tracks:
            tr.predict(t)
        out: list[Track | None] = [None] * len(dets)
        free = list(range(len(self.tracks)))
        strong = [i for i, d in enumerate(dets) if d.conf >= self.HIGH]
        weak = [i for i, d in enumerate(dets) if d.conf < self.HIGH]
        for indices, recovery in ((strong, False), (weak, True)):
            if not indices or not free:
                continue
            C = np.full((len(indices), len(free)), 1e6)
            for row, i in enumerate(indices):
                d = dets[i]
                for b, k in enumerate(free):
                    tr = self.tracks[k]
                    c = math.hypot(d.x - tr.s[0], d.y - tr.s[1])
                    if tr.locked() and d.side and d.side != tr.side and d.side_conf >= 0.9:
                        continue
                    if recovery and (not tr.confirmed() or d.name != tr.name or c > 1.0):
                        continue
                    if c > self.GATE + 0.5 * min(2, tr.miss):
                        continue
                    if d.name not in tr.names:
                        c += self.NAME_PEN
                    if d.side and d.side != tr.side:
                        c += 1.0
                    C[row, b] = c
            used = set()
            for row, b in _assign(C):
                if C[row, b] >= 1e5:
                    continue
                k = free[b]
                self.tracks[k].update(dets[indices[row]])
                out[indices[row]] = self.tracks[k]
                used.add(k)
            free = [k for k in free if k not in used]
        for k in free:
            self.tracks[k].miss += 1
        for i, d in enumerate(dets):
            if out[i] is not None or d.conf < self.HIGH:
                continue
            if any(n == d.name and math.hypot(d.x - jx, d.y - jy) <= 1.0 for n, jx, jy in self.junk_spots):
                continue
            self._next_id += 1
            tr = Track(d, t, self._next_id)
            self.tracks.append(tr)
            out[i] = tr
        for tr in self.tracks:
            if tr.junk(t):
                self.junk_spots.append((tr.name, tr.x0, tr.y0))
        self.tracks = [tr for tr in self.tracks if not tr.junk(t)]
        alive = set(map(id, self.tracks))
        return [tr if tr is not None and id(tr) in alive else None for tr in out]

    def snapshot(self, now: float) -> list[dict]:
        """Confirmed tracks seen within GHOST seconds (a flash that hid a unit does not kill it)."""
        return [tr.as_dict(now) for tr in self.tracks
                if tr.confirmed() and now - tr.seen <= (0.0 if tr.hits < 5 else self.GHOST)]
