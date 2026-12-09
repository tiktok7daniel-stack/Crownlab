# Model and vision compatibility

## FirstLight

The pinned original policy service accepts ordered FAIR ObservationV1 messages and an EpisodeConfigV1 with both decks. The service is local JSON Lines, not a game connection. Its recurrent state advances on each act request. Use the original offline runtime as the baseline.

## RoyaleFish

The upstream README explicitly requires 16.635 card data for its current checkpoints and an independently supplied compatible offline native engine. It warns that 15.535 card ordering differs. Do not mix the profiles. The project is explicitly offline-only. No patched engine or game binaries are imported here.

## KataCR

The original detection/classification models and reference evaluation environment are older than the target FirstLight baseline. Its published hand classifier covers Hog 2.6, not arbitrary decks. The original live verification pipeline targets Linux, not Windows. Recorded-video tests are the first integration target; do not assume broad card coverage, current-game compatibility or reliable reconstruction of exact hidden game state.

## Inventory

Run `py -3.12 scripts/model_inventory.py --runtime firstlight-original --card-data 15.535 --sha256` after checkout to report local checkpoint presence, hashes and profile eligibility. A matching profile is not proof of load compatibility. No weights are loaded by this script. RoyaleFish paths are reserved for a future separate checkout; the weights have not been imported. The two newer source revisions and license identifiers are recorded in config/models.json; only FirstLight is currently a linked submodule.

## Required validation

Record checkpoint hashes and upstream manifests; confirm actual card ordering, architecture, engine identity and feature schemas before loading. Run complete offline evaluation only with a matched profile. Evaluate KataCR on annotated video separately, then document missing fields before attempting an ObservationV1 adapter. Never substitute invented values for unavailable state.
