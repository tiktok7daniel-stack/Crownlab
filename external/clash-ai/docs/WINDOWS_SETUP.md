# Windows setup

VERIFIED on this host with Python 3.11.9, Git 2.56.1, PowerShell 7.6.9, RTX 4060 Laptop GPU with 8,188 MiB and driver 560.94. Standalone scrcpy 5.0.1 is installed. PowerShell 5.1 was REPORTED for earlier runs. A clean dependency install remains NOT RUN.

From the checkout root, use the existing environment or have the script create `.venv-yolo` using Python 3.11.9.

```powershell
.\scripts\setup-windows.ps1
.\scripts\setup-windows.ps1 -RunTests
```

[requirements-windows.txt](../requirements-windows.txt) captures `pip freeze --all`. New environments fetch the two CUDA 12.8 packages from the PyTorch CUDA index and the other pinned packages from the standard pip index. The capture contains both OpenCV distributions sharing the `cv2` namespace. Keep the existing validated environment when available, and rerun `import cv2` and offline tests after recreating it. Preserve driver and interpreter versions in any comparison. See [recovery](RECOVERY.md) for models and the local environment snapshot.

## Read-only phone launcher

```powershell
& 'C:\AI\clash-ai\Start-Clash-AI.ps1'
```

Authorize USB debugging, select the device, deck profile and capture height, then start a training match manually. The launcher uses the local scrcpy 4.1 server under `C:\AI\scrcpy-4.1\scrcpy-win64-v4.1` and leaves standalone scrcpy 5.0.1 installed. Use `-ScrcpyDirectory` for another 4.1 installation. The Start and Stop controls manage the read-only session.

Use the Phone profile for the deck identified in the Phase 02 footage. Restore its original local calibration PNGs if the launcher reports a missing reference. Choose Native for the upstream eight-card deck. Capture height defaults to 1280. GUI sessions write `runs/readonly-*/frames.jsonl`. Full frame and crop output requires `-SaveImages`.

To reprocess the saved images and produce diagnostic crops, use a fresh output directory.

```powershell
.\Start-Clash-AI.ps1 -Source runs/live-phone-test -Output runs/recheck-phone -SaveImages
```

See [Phase 02 validation](../reports/handoff/05-live-validation.md) for the local evidence backup and current USB prerequisite.

For the original tactical deck, launch with `-Deck native`. Use `-Console -Duration 55` for a bounded diagnostic run, `-Output` for a fresh log path, and `-SaveImages` if local screenshots of battle-accepted frames are required. The session ends on video disconnection rather than reusing a stale frame. The GUI warns when Phone is selected and only partial tactical support is available. See [Phase 03](../reports/handoff/07-native-live-validation-ar.md).

For the CR-Bot replay experiment, select `-Engine cr-bot -Deck hog26` and provide an exact-video reviewed sidecar with `-Evidence`. `-PolicyDevice cpu` selects actor inference on the CPU. Perception still uses the existing CUDA detector. The launcher reports missing or incompatible input with the reason and requires explicit Native Brain selection to use the original engine. See the [Phase 04 commands](../reports/handoff/08-neural-deck-validation-ar.md).
