# RoyaleMind-focused migration — initial review

Snapshot: cc89b707ff770beef54397f48f4aaec047a333d9. This is batch 1 of 3 of a Windows installation upload. Do not treat it as a complete release.

## Verified repository inventory

- The development source is under source/. app/ and app.new/ are installed snapshots; do not overwrite them with unbuilt source.
- source/src/royale/royalemind/live_client contains all 17 modules listed in memory_runtime.py (84 Python files recursively).
- The RoyaleMind arena detector ONNX and metadata are already present.
- The frozen directory contains metadata.json but not approved.onnx. The supplied RoyaleMind distribution also lacked that weight file according to the archive review. Obtain weights only through the publisher's authorized distribution and check integrity.
- The existing adapter is read-only observation, not an end-to-end live model integration. Do not report runtime readiness from file existence.

## Changes in this review

FirstLight and CRForge are retired from the product navigation; their old URLs resolve to model inventory. Backend dependencies and historical source are preserved until a dependency audit and successful builds justify deletion. The model page exposes real desktop-reported integration status, not fabricated data. Privacy and setup copy reflect the existing optional observation backend. No access-control, automation or memory reader behavior is changed.

## Remaining verification

Wait for the other upload batches to finish, reconcile the source tree against the installed snapshots, audit third-party redistribution rights, and test the React build and desktop startup in the Windows development environment. The two installed snapshots and web/dist were not rebuilt by this commit. Do not merge or deploy this review until the current main and tests have been checked.
