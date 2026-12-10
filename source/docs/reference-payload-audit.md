# Reference package audit — 2026-12-10

Scope: user-supplied RoyaleMind(1).rar, backend-resources/payload, compared against Crownlab codex/royalemind-ui-parity before this audit. Read-only inspection; no reference executables or readers were run.

## Results

- Top-level live_client Python files: 85 reference, 84 candidate by name. 72 normalized Git blob hashes match; 12 differ and 1 is absent. CRLF was normalized to LF for Python source only.
- Absent: stream_overlay.py.
- Differing: abilities.py, access_client.py, emote_weights.py, game_build.py, live_replay.py, memory_play.py, memory_policy.py, mouse_input.py, setup_check.py, touch_stream.py, vision_hud.py, vision_observer.py. Differences are not automatically defects and should not be overwritten without reviewing provenance and licensing.
- Runtime helpers: 8/8 names present, 7/8 Git blob hashes match; the touch JAR differs.
- Frozen metadata matches. approved.onnx is absent in both the supplied reference and the candidate. Reference bundle manifest declares server access mode.
- Crownlab's current adapter declares read-only memory observation and screen-derived model input; remote access is disabled. Neither runtime success nor live model accuracy has been established.
- No proprietary source, binaries, or activation data were copied or replaced during this audit.

## Repeatable check

Run the new scripts/audit_reference_payload.py with the extracted reference payload directory and Crownlab's src/royale/royalemind directory as arguments. The tool compares file hashes without importing either package. It does not prove execution, permission to redistribute, or compatibility.

The two audit unit tests were run using synthetic files in an isolated Linux environment. Windows, emulator attachment, and runtime inference were not tested.

## Release gates

Verify authorization and provenance for any third-party components; obtain a legitimately licensed model if required. Validate observation independently against permitted recorded or synthetic fixtures, including failure and stale data cases. Build and test the Windows package before declaring readiness. Do not equate file presence or a matching reference version with a functioning runtime.
