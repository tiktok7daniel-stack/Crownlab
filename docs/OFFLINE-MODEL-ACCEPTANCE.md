# Offline model acceptance — stage 2
Date: 2026-12-10. Inspected Crownlab revision 50727e4a675724f198ffe2df50d61b5b27bf5ffc.

Scope: independent, offline research only. No official game connection, memory reading, root changes, live model integration, training, or automated gameplay.

## Evidence
- Reviewed Crownlab firstlight_sim.py (blob 6d35ed7e038f99da266c718b92355b90ef701a3b) and model_manager.py (blob bdbd1896264266cf4f7e987a3310a31dcb61cbe8). The existing research candidate is FirstLight V4 General step 460. Upstream GitHub repository metadata reports Apache-2.0; its public checkpoints/General directory lists checkpoint-step-00000460.pt, 48,379,342 bytes, Git blob 3aeae2472796c2ff224cd423937fb38c7d211b45. Source: https://github.com/Jaasssoooonnnnn/FirstLight_CR/tree/main/checkpoints/General . This is repository metadata, not a local download, license audit of every asset, or verification of the checkpoint SHA-256.
- Actual available environment: Linux, Python 3.13.5, torch 2.10.0+cpu, CUDA unavailable. A synthetic 2-input/2-output linear network with known weights returned [[2.0, 6.0]] for [[1.0, 2.0]] under torch.inference_mode. PASS: generic CPU inference only.
- Re-ran the existing CRForge preflight fixture tests against the previously reconstructed files. git hash-object matched the module blob d15a4ec3d61b6e152765cc419d3101020a814c38 and test blob 20eee21fb7ec7312115dc2a4c1fc0666dc547929. python -m unittest discover -s tests -v: 6 tests passed in 0.026 s.
- Actual preflight at the default configured research paths: Java and javac present; remaining 9 of 11 checks missing. No pinned table version found. headless_files_ready=false, visualizer_files_ready=false, model_visualizer_files_ready=false, runtime_verified=false. The CRForge and FirstLight path overrides are unset, and crforge_env and jpype are not installed in the available Python. No candidate engine/checkpoint found in the inspected research roots. This does not describe the owner's Windows PC.
- The model file was not downloaded or loaded. No real model inference or simulated match was completed.

## Gate result: BLOCKED
Public listing and synthetic inference checks succeeded; the actual model acceptance gate is not passed. A reviewed local offline engine, authorized simulator data, compatible isolated runtime and the permitted model file are prerequisites. Do not equate public availability, a checksum, or synthetic inference with model compatibility, strength, or readiness. No production code, installer or release changed in this stage.

## Follow-up: bootstrap verification
- Inspected revision d220a8613728b5a291eab82daa5c766ca32d1d52. Reconstructed the existing prepare_crforge_research.py in an isolated Linux scratch tree; git hash-object matched GitHub blob 74b6319289e7e584837689db558289401d405e83 (7481 bytes).
- Added and executed source/tests/test_research_bootstrap_plan.py (blob cf1c55b903b405d99b9d703aec2fb24ded91ef04). Three tests passed in 4.167 seconds: read-only plan on nonexistent directory, preservation of existing files, and explicit refusal of provisioning on unsupported platform before writing.
- Actual environment: Python 3.13.5, OpenJDK/JDK 21.0.12.1, uv available; crforge_env, jpype and onnxruntime not installed. git ls-remote against https://github.com/voonhous/crforge.git HEAD failed with "Could not resolve host: github.com" (exit 128). No remote clone or package installation was performed.
- BLOCKED: actual Windows provisioning requires an authorized Windows machine with network access and separately approved local simulator data. No model file fetched, inference acceptance test, game access, live integration, build, or release. The added tests are CLI planning/safety tests, not simulator execution.
