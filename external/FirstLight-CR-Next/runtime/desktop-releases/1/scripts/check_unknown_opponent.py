"""Exercise the loaded V4 policy with synthetic, FAIR local observations."""

from dataclasses import replace

import torch

from native_runner.contracts import (
    ActionKind,
    ActionMaskV1,
    ObservationTier,
    ObservationV1,
    PlayerStateV1,
    TowerStateV1,
)
from native_runner.training.v4.catalog import PAD_CARD_VOCAB_ID, UNKNOWN_CARD_VOCAB_ID
from native_runner.training.v4.expert import POLICY_DECISION_TICKS, FIRST_POLICY_DECISION_TICK


def check_unknown_opponent(policy, tower_troop_id):
    """Verify distinct public reveals, strict rejection, and reset on a loaded model."""
    tensorizer = policy.tensorizer
    catalog = tensorizer.catalog
    deck = tuple(tensorizer.deck)
    hand = deck[:4]
    actor = PlayerStateV1(
        owner=0, deck=deck, hand=hand, cycle=deck[4:], elixir_exact=5.0,
        private_state_visible=True,
        metadata={
            "hand_slot_by_card": {str(card): slot for slot, card in enumerate(hand)},
            "hand_runtime_by_slot": {str(slot): {"form_code": 0} for slot in range(len(hand))},
        },
    )
    # Synthetic towers and a wait-only mask keep this a checkpoint smoke test.
    tower_troop_by_owner = (tower_troop_id, 159_000_000)
    towers = tuple(
        TowerStateV1(
            entity_id=entity_id, owner=owner, tower_kind=kind, position=(x, y),
            hitpoints=3000.0, max_hitpoints=3000.0,
            tower_troop_id=tower_troop_by_owner[owner] if kind != "king" else None,
        )
        for entity_id, owner, kind, x, y in (
            (1, 0, "king", 9000, 3000), (2, 0, "princess_left", 3500, 6500),
            (3, 0, "princess_right", 14500, 6500), (4, 1, "king", 9000, 29000),
            (5, 1, "princess_left", 3500, 25500), (6, 1, "princess_right", 14500, 25500),
        )
    )
    first = ObservationV1(
        tier=ObservationTier.FAIR, owner=0, tick=FIRST_POLICY_DECISION_TICK,
        episode_id="unknown-opponent-smoke", phase="regulation", towers=towers,
        players=(actor, PlayerStateV1(owner=1)),
        action_mask=ActionMaskV1(
            kinds={ActionKind.WAIT.value: True},
            reasons={"effective_elixir": actor.elixir_exact, "reserved_elixir": 0.0},
        ),
    )
    reveals = tuple(card for card in catalog.raw_card_ids if card not in deck)[:9]
    if len(reveals) != 9:
        raise ValueError("Smoke test requires nine catalog cards outside the selected deck")
    own_ids = sorted(catalog.vocab_id(card) for card in deck)

    def observe(observation, known):
        batch = tensorizer.tensorize(observation)
        if batch.own_cards.card_vocab_id[0].tolist() != own_ids:
            raise RuntimeError("Selected own deck changed during the unknown-opponent check")
        opponent = batch.opponent_cards
        ids = sorted(catalog.vocab_id(card) for card in known)
        missing = 8 - len(ids)
        expected_ids = ids + [PAD_CARD_VOCAB_ID] * missing + [
            UNKNOWN_CARD_VOCAB_ID if missing else PAD_CARD_VOCAB_ID
        ]
        expected_mask = [True] * len(ids) + [False] * missing + [bool(missing)]
        if (opponent.card_vocab_id[0].tolist() != expected_ids
                or opponent.mask[0].tolist() != expected_mask
                or opponent.runtime_features[0, -1, 15].item() != missing / 8.0):
            raise RuntimeError(f"Opponent tensor does not match {len(ids)}/8 public reveals")
        return policy.decide(observation).inference_ms

    def with_reveals(observation, cards, tick):
        return replace(observation, tick=tick, players=(actor, PlayerStateV1(owner=1, revealed_cards=cards)))

    counts, inference_ms, rejections = [], [], []
    try:
        policy.start_episode(first, initial_elixir={0: actor.elixir_exact})
        initial_state = policy.state
        for index, (seen, known) in enumerate((
            ((), ()), (reveals[:1], reveals[:1]), ((), reveals[:1]),
            (reveals[1:3], reveals[:3]), (reveals[3:8], reveals[:8]),
        )):
            observation = with_reveals(first, seen, first.tick + index * POLICY_DECISION_TICKS)
            inference_ms.append(observe(observation, known))
            counts.append(len(known))
        policy.end_episode()
        if policy.state is not None:
            raise RuntimeError("Ending the episode retained recurrent state")

        restarted = replace(first, episode_id="unknown-opponent-smoke-restart")
        policy.start_episode(restarted, initial_elixir={0: actor.elixir_exact})
        if not (torch.equal(policy.state.hidden, initial_state.hidden)
                and torch.equal(policy.state.cell, initial_state.cell)):
            raise RuntimeError("Restarting the episode did not reset recurrent state")
        inference_ms.append(observe(restarted, ()))
        counts.append(0)

        for cards, reason in (
            ((max(catalog.raw_card_ids) + 1,), "global card catalog is missing public opponent cards"),
            (reveals, "opponent publicly revealed more than eight cards"),
        ):
            policy.end_episode()
            policy.start_episode(first, initial_elixir={0: actor.elixir_exact})
            try:
                policy.decide(with_reveals(first, cards, first.tick))
            except ValueError as error:
                if reason not in str(error):
                    raise
                rejections.append(reason)
            else:
                raise RuntimeError(f"Expected V4 to reject input: {reason}")
    finally:
        policy.end_episode()

    return {
        "source": "synthetic_fair_observations",
        "known_opponent_card_counts": counts,
        "inference_ms": inference_ms,
        "rejections": rejections,
        "episode_reset_verified": True,
    }
