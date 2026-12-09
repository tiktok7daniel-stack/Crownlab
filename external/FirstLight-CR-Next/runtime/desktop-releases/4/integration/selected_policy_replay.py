"""Run an annotated offline replay through an already selected V4 policy."""
import json

from integration.benchmark_policy import validate_schedule
from integration.replay_observation import validate_record


def run_selected_replay(policy, path, tower_troop_id):
    from native_runner.contracts import ObservationV1
    from native_runner.training.v4.expert import FIRST_POLICY_DECISION_TICK, POLICY_DECISION_TICKS

    payload = json.loads(path.read_text(encoding="utf-8-sig"))
    return run_observations(
        policy, payload, tower_troop_id, ObservationV1.from_mapping,
        FIRST_POLICY_DECISION_TICK, POLICY_DECISION_TICKS,
    )


def run_observations(policy, payload, tower_troop_id, contract_factory, first_tick, step):
    source = payload.get("source")
    if source != "annotated_offline_replay":
        raise ValueError("Only annotated offline replay records are supported")
    observations = [
        validate_record({"source": source, "observation": raw}, contract_factory)
        for raw in payload["observations"]
    ]
    validate_schedule(observations, first_tick, step)
    owner = policy.actor_owner
    selected_deck = set(policy.tensorizer.deck)
    for observation in observations:
        if observation.owner != owner or observation.time.tick_ms != 50:
            raise ValueError("Replay actor or tick duration differs from the selected V4 policy")
        actor = next(player for player in observation.players if player.owner == owner)
        if set(actor.deck) != selected_deck:
            raise ValueError("Replay actor deck differs from the selected deck")
        for tower in observation.towers:
            if tower.owner == owner and tower.tower_kind != "king" and tower.tower_troop_id != tower_troop_id:
                raise ValueError("Replay actor tower troop differs from the selected tower troop")

    initial = observations[0]
    opponent = next(player for player in initial.players if player.owner != owner)
    if opponent.revealed_cards:
        raise ValueError("Initial observation must start with an unknown opponent deck")
    actor = next(player for player in initial.players if player.owner == owner)
    decisions = 0
    try:
        policy.start_episode(initial, initial_elixir={owner: actor.elixir_exact})
        for observation in observations:
            if observation.tick < first_tick:
                policy.tensorizer.tensorize(observation, validate=True)
            else:
                policy.decide(observation)
                decisions += 1
    finally:
        policy.end_episode()

    return {"source": source, "observations": len(observations), "decisions": decisions,
            "episode_closed": True}
