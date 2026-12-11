"""Replay recorded Clash Farmer policy inputs with the explicitly selected checkpoint."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np

from model_stop import StopSignal

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from royale.policy import load_checkpoint


def replay_scores(play, cards, hand, names):
    """Model output for an offline recorded hand, not live legal-action odds."""
    ids = list(dict.fromkeys(hand))
    score = float(play[0])
    if not math.isfinite(score):
        raise ValueError("Non-finite policy play score")
    p_play = 1 / (1 + math.exp(-score)) if score >= 0 else math.exp(score) / (1 + math.exp(score))
    logits = [float(cards[0, cid]) for cid in ids]
    if not all(math.isfinite(value) for value in logits):
        raise ValueError("Non-finite card score")
    values = [math.exp(value - max(logits)) for value in logits] if logits else []
    total = sum(values)
    return {"schema": "crownlab.policy-review/1", "source": "farmer_policy_replay",
            "play_probability": p_play,
            "cards": [{"name": names[cid], "probability": value / total}
                      for cid, value in zip(ids, values)] if total else [],
            "scope": "recorded hand; legality and affordability not established"}


def decisions(session, meta, steps):
    history = meta["n_en"] + meta["n_own"]
    hand_size = meta["n_hand"]
    names = {card_id: name for name, card_id in meta["vocab"].items() if name}
    for step in steps:
        if step.get("o"):
            continue
        x = np.asarray([step["x"]], np.float32)
        ids = np.asarray([step["ids"]], np.int64)
        if (x.shape != (1, 5 + 4 * history) or not np.isfinite(x).all()
                or ids.shape != (1, history + hand_size)
                or not ((ids >= 0) & (ids <= max(names))).all()):
            raise ValueError("The record contains a row outside the Farmer policy input contract.")
        play, cards, _ = session.run(None, {"x": x, "ids": np.pad(ids, ((0, 0), (0, 1)))})
        hand = [card_id for card_id in ids[0, history:] if card_id in names]
        event = {"frame": step["t"], "execution_preview": {"status": "control_disabled", "space": "farmer_tile"},
                 "policy_review": replay_scores(play, cards, hand, names)}
        if not hand or float(play[0]) < 0:
            yield dict(event, outcome="neural_wait")
            continue
        card_id = max(hand, key=lambda value: cards[0, value])
        _, _, tiles = session.run(None, {"x": x, "ids": np.column_stack((ids, [card_id]))})
        if not np.isfinite(tiles).all():
            raise ValueError("Non-finite policy tile score")
        y, x_tile = divmod(int(np.argmax(tiles[0])), 18)
        yield dict(event, outcome="proposal", decision={"card": names[card_id], "x": x_tile, "y": y})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--record", type=Path, required=True)
    parser.add_argument("--stop-file", type=Path)
    args = parser.parse_args()
    stop = StopSignal(args.stop_file)

    def send(event):
        print(json.dumps(event, allow_nan=False), flush=True)

    try:
        data = args.checkpoint.read_bytes()
        session, meta = load_checkpoint(args.checkpoint, data=data)
        digest = hashlib.sha256(data).hexdigest()
        steps = json.loads(args.record.read_text(encoding="utf-8-sig"))["steps"]
        if not isinstance(steps, list) or not any(not step.get("o") for step in steps):
            raise ValueError("The record has no first-person Farmer policy inputs.")
        send({"status": f"{args.checkpoint.name} · SHA-256 {digest} · CPU · read-only replay"})
        for event in decisions(session, meta, steps):
            if stop.is_set():
                return
            send(event)
        send({"status": "Clash Farmer policy replay complete · 0 game inputs"})
    except Exception as error:
        sys.exit(f"{args.checkpoint.name}: {error}")


if __name__ == "__main__":
    main()
