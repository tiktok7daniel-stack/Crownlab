# Windows desktop setup

From PowerShell in a fresh checkout of the private repository, run:

```powershell
powershell -NoProfile -File .\setup.ps1 -CheckModels
```

Requires Git and Python 3.12 with the Windows py launcher and Tkinter. If local execution policy blocks scripts, review the script and your organization's policy before allowing execution.

The setup prepares the pinned upstream, creates or reuses its virtual environment, installs the pinned upstream requirements, checks dependency consistency, creates a local English-commented .env only if absent, validates the project and source-matched translations, applies the English patches and reports desktop dependencies and CUDA availability. `-SkipDependencies` skips package installation; `-CheckModels` additionally invokes upstream tools/check_install.py to load the five original release models on CPU and verify companion data. It requires the real release checkpoint files. It does not configure or install a GPU-specific PyTorch build, start MuMu, modify a game, or enable online play.

An existing .env and unrelated source edits are preserved. Configure the dedicated offline VM using the pinned FirstLight installation guide before using launch.cmd. CUDA availability is reported, not assumed. The separate KataCR Linux environment and RoyaleFish 16.635 profile are not installed by this script.

## Diagnostics only

After setup, run `upstream\firstlight\.venv\Scripts\python.exe scripts\runtime_diagnostics.py`. The command does not read or print .env contents. Passing desktop checks do not prove model inference, CUDA speed, emulator readiness or game connectivity.

The setup script has not been executed on the target Windows machine. If a command fails, keep the full terminal error; do not bypass the checks.
