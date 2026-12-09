# Clash-AI-Next engineering notes

Evaluate the native architecture first. FirstLight is a separate historical project. Preserve both projects and the original checkpoints. Baseline work covers preservation, reproducibility and offline evidence. New architecture, training and integration require their own task.

- `clashai/` contains perception, tactical decisions and device code. `scripts/` contains entry points. `tests/` is the offline regression suite. `assets/`, `data/`, `models/` and `learning/` contain upstream runtime inputs and evidence. `docs/` and `reports/` record handoff status.
- Treat code, Git refs and checksummed artifacts as primary evidence. Use `HANDOFF.md` and upstream reports for historical context, and record new measurements with the command, environment and result.
- Use `python -m pytest -q tests`, synthetic inference and `play_smart.py --dry`. Official game work is read-only. Device action tests require an authorized private or offline environment. Avoid public matchmaking automation and anti-cheat bypasses.
- Use VERIFIED for observed session results, REPORTED for inherited claims, INFERRED for code conclusions, NOT RUN for unexecuted checks and BLOCKED for missing prerequisites.
- Keep secrets, recordings containing player identifiers, caches and virtual environments outside Git. Review archive contents and licenses before push. Record local-only evidence with a checksum and restore path.
- Preserve upstream history and attribution. Push only to the owner's approved private destination. Use a separate development branch after baseline verification.
- Known limits include variable-frame-rate timestamps, spectator UI gating, upstream USB/scrcpy 4.1 expectations and unvalidated tactical quality.
- Launch read-only phone analysis with `Start-Clash-AI.ps1`. Its Phone profile recognizes the local labelled deck using calibration PNGs in `runs/live-phone-test/`. The Native profile uses upstream templates. Only cards in the native `DECK` reach Brain, independently of recognition coverage. Keep the scrcpy control channel disabled for this launcher.
- Use `scripts/benchmark_hand.py` with the labelled phone frames to compare perception changes. Scope the benchmark to one captured match. The [Phase 02 handoff](reports/handoff/06-codex-final-report-ar.md) records the current fallback and recovery paths.

See [project status](docs/PROJECT_STATUS.md), [recovery](docs/RECOVERY.md), and the [shared knowledge base](https://github.com/tiktok7daniel-stack/AI-Knowledge-Base).
