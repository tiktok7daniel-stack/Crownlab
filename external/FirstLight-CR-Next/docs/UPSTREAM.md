# Upstream source baseline

FirstLight CR is pinned as a Git submodule at `upstream/firstlight`.

- Source: https://github.com/Jaasssoooonnnnn/FirstLight_CR
- Revision: `4c82496ad5af49a3c7ea2392f26ff7bac33d9707`
- License: Apache-2.0 (see the upstream LICENSE and applicable notices).
- Original entry point: `upstream/firstlight/launch_interface.cmd`.

Run `git submodule update --init --recursive` from the repository root to obtain the pinned source. Keep upstream source and project-specific changes separate; do not copy game APKs or credentials into the repository. Model files must be checked for licensing, compatibility and integrity separately.

The pinned baseline is the original offline application. It has not been localized or integrated with KataCR yet. The user's local modified ClashMaster source is not identical to this baseline and must be reconciled before reuse.
