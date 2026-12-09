# Verification and evaluation

Run `py -3.12 scripts/verify_project.py` from the project root on Windows, or `python3 scripts/verify_project.py` with Python 3.12 on Linux. No game, GPU, checkpoints, or network connection are needed for these unit tests.

After preparing the pinned upstream, add `--check-upstream` to validate the source revision, blob hashes, translation lines and Python syntax. The command does not change the upstream files.

The GitHub Actions workflow runs offline checks on Windows and Ubuntu, with a separate pinned-source localization job. It deliberately does not download model weights or start a game. Workflow execution and results must be confirmed in the Actions tab.

## Offline model evaluation prerequisites

1. Prepare the original FirstLight offline environment using its pinned documentation and locally authorized resources.
2. Verify checkpoint provenance, SHA-256, runtime identity and card-data compatibility. Keep the 15.535 and 16.635 profiles separate.
3. Run the upstream evaluator with matching checkpoints and explicitly specified deck/forms, seeds and ruleset. Start with one smoke-test match; then use side-swapped matches for comparisons.
4. Save the original identity, match and summary reports locally. Record actual completed games, wins, draws, truncations, rejected actions and latency. Do not interpret a synthetic fixture or passing unit test as a completed match.

No CUDA or game-runtime evaluation is performed by CI. The current vision audit does not produce policy-ready observations; annotated replay contract validation alone does not establish model compatibility.
