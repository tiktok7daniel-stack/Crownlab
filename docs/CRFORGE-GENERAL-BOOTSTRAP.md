# CRForge 17.456 general policy bootstrap

The Crownlab script `source/scripts/train_crforge_general.py` adapts
`crforge/python/examples/ppo.py` at commit `81c05ce30c02180c3a03234ce6f77a3ea40e15cd`
(Apache-2.0). It rotates four deck families through the same masked policy and
evaluates each separately. The simulator used the local 17.456.261209 tables.

On 2026-12-11, a two-update CUDA smoke run on the local RTX 4060 completed 512
training decisions without simulator faults. It evaluated four battles per
deck at updates 0, 1 and 2. Every deck scored 0/4 against the scripted bot at
each point. The resulting local checkpoint is an untrained experimental
artifact and is **not** a ready Crownlab live-play model. It was not added to
the app or published. The smoke run is evidence that the training pipeline
runs, not evidence of a useful policy.

Remaining gates: sustained training with complete episodes and held-out seeds;
multi-deck evaluation against stronger opponents; a verified adapter from
live memory fields and vocabulary to the exact simulator schema; action
mapping and post-action confirmation on recordings; then a supervised live
test. The current RoyaleMind metadata has the same 7024/2307 tensor dimensions
but a different vocabulary, data version and content hash. Equal dimensions
do not establish compatible meaning.
