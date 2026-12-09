# Recorded observation adapter

The KataCR StateBuilder at the pinned revision exports elapsed seconds, classifier indices (next card followed by four hand cards), integer elixir and unit records with class, side, cell position and optional image crops. It does not directly export FirstLight's complete FAIR ObservationV1 or EpisodeConfigV1. Classifier indices are not game card IDs. Image crops are not exact hitpoints. An empty detection list is not proof of an empty arena.

## Run the structural audit

Export one recorded frame as JSON, converting NumPy arrays to ordinary arrays and scalar values to JSON numbers. Optional image crops may be omitted. Run `py -3.12 -m integration.vision_audit path/to/state.json` from the repository root. A structurally valid result is explicitly not policy-ready.

## Validate independently annotated records

Prepare an offline annotation envelope with `source` set to `annotated_offline_replay` and `observation` holding the actual FirstLight ObservationV1 encoding from the pinned contract. Run `py -3.12 -m integration.replay_observation path/to/annotation.json` after preparing the upstream source. The tool rejects missing critical fields, opponent private data, incomplete tower lists and missing legality masks before invoking the upstream contract. It does not infer unavailable fields, invoke the policy, or prove that annotations are accurate. Full model tensorization, episode configuration, observation sequence validation and coordinate/class mapping remain pending.

## Tests

`py -3.12 -m unittest discover -s tests` runs the project tests. The new tests exercise the structural audit and early rejection gates with synthetic fixtures only. Real recorded video, detector weights and independently reviewed annotations are required for an actual integration result. No online transport or automated gameplay is included.
