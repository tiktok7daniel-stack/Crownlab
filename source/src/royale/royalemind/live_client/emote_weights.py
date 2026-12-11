"""Per-slot weights for the 8 equipped emote slots (Settings: Emote slot chances).

`None` keeps the original uniform pick, bit for bit. A list of 8 whole numbers 0..100 sets each slot's
relative chance: a slot's share is its weight divided by the total (`[10, 50, 0, 0, 0, 0, 0, 0]` gives slot 1
about 16.7% and slot 2 about 83.3%; weights that add up to 100 are exact percentages). A 0 skips that slot.
All eight at 0 means "never tap my own emote slots": LarryZero sends its reviewed text reply instead.
Kept free of heavy imports so the session request and the desktop backend can validate with it.
"""

EMOTE_SLOT_COUNT=8
MAX_EMOTE_SLOT_WEIGHT=100
EMOTE_SLOT_WEIGHTS_ERROR='Emote slot chances must be 8 whole numbers from 0 to 100.'


def clean_emote_slot_weights(weights):
    """Validate and canonicalise. Returns None (uniform) or a list of 8 ints; raises ValueError otherwise.

    Equal positive weights are the uniform pick, so they canonicalise to None and keep the original RNG path."""
    if weights is None:return None
    if not isinstance(weights,(list,tuple)) or len(weights)!=EMOTE_SLOT_COUNT:raise ValueError(EMOTE_SLOT_WEIGHTS_ERROR)
    if any(type(w) is not int or not 0<=w<=MAX_EMOTE_SLOT_WEIGHT for w in weights):raise ValueError(EMOTE_SLOT_WEIGHTS_ERROR)
    values=list(weights)
    if values[0]>0 and all(w==values[0] for w in values):return None
    return values


def emote_slots_off(weights):
    """True when custom weights turn every emote slot off (all 0)."""
    return weights is not None and not any(weights)
