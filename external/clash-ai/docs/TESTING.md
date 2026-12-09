# Offline tests

```powershell
.\.venv-yolo\Scripts\python.exe -m pytest -q tests
.\.venv-yolo\Scripts\python.exe scripts/play_smart.py --dry recordings/player-view.mp4 --out runs/player-recheck
```

If pytest fails during Windows temporary-directory teardown, rerun with a fresh dedicated `--basetemp` path. Pytest owns that directory. The low-FPS regression uses a synthetic 1 FPS file with the real PyAV decoding path and substitutes the detector so it can run without a GPU or a device.

For a checkout under a directory with unrelated pytest configuration, use `--confcutdir .` to keep discovery inside the checkout.

Synthetic inference checks both the detector and placement checkpoint. Inspect the cases and environment in the [baseline validation report](../reports/BASELINE_VALIDATION.md). Replays emit proposals and diagnostic images. Treat strategic correctness, game outcomes and live action integration as separate verification tasks.
