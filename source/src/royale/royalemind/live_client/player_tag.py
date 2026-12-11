"""Clash Royale player #TAGs from the battle's two account keys (owner-approved: own_tag / opp_tag).

The battle world holds a pointer to each side's account key at +0x30 (side 0) and +0x38 (side 1); the readers
already compare deployment commands against those 8 bytes to tell who played a card. The world-search modes
(world, worldscan, worldstate, worldlink) that a battle attach runs once print the raw bytes as ``player_keys``
(two 16-digit hex strings, memory order). Per-tick state reads never do.

An account key is Supercell's LogicLong: two little-endian int32s, ``high_id`` then ``low_id``. The tag is
``(low_id << 8) | high_id`` written in base 14 with the alphabet ``0289PYLQGRJCUV`` behind a ``#``
(``(0, 1)`` -> ``#2PP``). Anything that is not a plausible real account (high_id outside 0..255, low_id <= 0,
both sides equal, all-zero bot or Trainer keys) gives ``None``, so a bad or reversed read is omitted rather
than guessed.

Pure functions only: no I/O.
"""
from __future__ import annotations

import re
import struct

TAG_ALPHABET = '0289PYLQGRJCUV'
_BASE = len(TAG_ALPHABET)
_TAG_RE = re.compile(r'#?([0289PYLQGRJCUV]{3,16})')
_HEX_KEY_RE = re.compile(r'[0-9a-fA-F]{16}')
MAX_HIGH_ID = 255
MAX_LOW_ID = 0x7FFFFFFF


def encode_player_tag(high_id: int, low_id: int) -> str | None:
    """Supercell (high_id, low_id) -> '#TAG', or None when it is not a real account id."""
    if type(high_id) is not int or type(low_id) is not int:
        return None
    if not 0 <= high_id <= MAX_HIGH_ID or not 0 < low_id <= MAX_LOW_ID:
        return None
    n = (low_id << 8) | high_id
    out = []
    while n:
        n, rem = divmod(n, _BASE)
        out.append(TAG_ALPHABET[rem])
    return normalize_player_tag('#' + ''.join(reversed(out)))


def decode_player_tag(tag: str | None) -> tuple[int, int] | None:
    """'#TAG' -> (high_id, low_id); the inverse of encode_player_tag. None when the tag is malformed."""
    clean = normalize_player_tag(tag)
    if clean is None:
        return None
    n = 0
    for ch in clean[1:]:
        n = n * _BASE + TAG_ALPHABET.index(ch)
    high_id, low_id = n & 0xFF, n >> 8
    return (high_id, low_id) if encode_player_tag(high_id, low_id) == clean else None


def decode_account_id_bytes(raw: bytes | bytearray | None) -> str | None:
    """The 8 raw bytes of one account key (memory order) -> '#TAG', or None."""
    if not isinstance(raw, (bytes, bytearray)) or len(raw) != 8:
        return None
    high_id, low_id = struct.unpack('<ii', bytes(raw))
    return encode_player_tag(high_id, low_id)


def normalize_player_tag(tag: str | None) -> str | None:
    """'#2PP' / '2pp' -> '#2PP'; None unless it is 3..16 characters of the tag alphabet (after the '#')."""
    if not isinstance(tag, str):
        return None
    m = _TAG_RE.fullmatch(tag.strip().upper())
    if m is None:
        return None
    body = m.group(1)
    if body[0] == '0':   # a leading zero digit cannot come out of the base-14 encoding
        return None
    return '#' + body


def player_tags_from_keys(keys) -> tuple[str | None, str | None]:
    """A world row's ``player_keys`` (two hex strings, side 0 then side 1) -> (tag of side 0, tag of side 1).

    Both are None when the row has no usable pair or the two sides carry the same key (not a real 1v1)."""
    if not isinstance(keys, (list, tuple)) or len(keys) != 2:
        return None, None
    raws = []
    for key in keys:
        if not isinstance(key, str) or not _HEX_KEY_RE.fullmatch(key):
            return None, None
        raws.append(bytes.fromhex(key))
    if raws[0] == raws[1]:
        return None, None
    return decode_account_id_bytes(raws[0]), decode_account_id_bytes(raws[1])


def player_tags_from_rows(rows, world_address: str | None = None) -> tuple[str | None, str | None]:
    """Side 0 / side 1 tags from the first world row carrying ``player_keys`` (for ``world_address`` when given)."""
    if not isinstance(rows, list):
        return None, None
    want = _addr(world_address)
    for row in rows:
        if not isinstance(row, dict) or row.get('kind') != 'world' or 'player_keys' not in row:
            continue
        if want is not None and _addr(row.get('address')) != want:
            continue
        tags = player_tags_from_keys(row['player_keys'])
        if tags != (None, None):
            return tags
    return None, None


def seat_tags(tags: tuple[str | None, str | None], own) -> dict:
    """(side 0 tag, side 1 tag) and the verified seat -> {'own_tag': ..., 'opp_tag': ...}, omitting unknown ones."""
    if own not in (0, 1) or type(own) is not int or not isinstance(tags, (list, tuple)) or len(tags) != 2:
        return {}
    out = {}
    mine, theirs = normalize_player_tag(tags[own]), normalize_player_tag(tags[1 - own])
    if mine is not None:
        out['own_tag'] = mine
    if theirs is not None and theirs != mine:
        out['opp_tag'] = theirs
    return out


def _addr(value) -> int | None:
    try:
        return int(value, 16) if isinstance(value, str) else (int(value) if type(value) is int else None)
    except ValueError:
        return None
