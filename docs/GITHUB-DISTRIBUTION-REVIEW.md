# GitHub distribution and updates — delivery review

## What this branch does
The last observed workflow run (48489265409) built React, passed an offline navigation smoke test, compiled the launcher and smoke-tested a synthetic installer. Uploading the Actions artifact failed because the account's artifact storage quota was exhausted. This branch preserves those test gates and routes the **UI-only** ZIP and SHA-256 to a private GitHub prerelease, distinct from the versioned automatic-update channel. It verifies both asset sizes before publishing the draft. It does not publish an actual full installer or enable automatic installation.

## Production prerequisites
1. Keep main as the canonical source after review and merge. Do not build from the developer's local path, old snapshots or uncommitted changes.
2. Stage a clean application-only distribution from a specific commit. Audit all bundled third-party code and assets for redistribution rights, exclude local configs, credentials, history and private user data. Install reproducible authorized dependencies; do not copy opaque local runtime wholesale. Missing LarryZero weights must be reported, not substituted with unverified weights.
3. Build the React assets into the staged distribution, compile launcher and build the real installer. Validate on a disposable Windows environment with no game automation or protected service access. Installer currently refuses a nonempty directory; test upgrades and rollback separately.
4. Sign the installer and update metadata with a trusted signing identity. Each GitHub release asset must be under 2 GiB. If the full installer is too large, use a properly authenticated signed multipart distribution or reduce dependencies.
5. The repository is private. Users need authenticated access; never put a shared GitHub token in an installer or app. Implement a user-authorized read-only credential flow, version checking, signature validation, staging, rollback and restart. Current royale/updater.py reads a local Git checkout, not GitHub releases; release_metadata.py validates shape and hashes only, not signatures. No automatic application of releases is enabled.
6. Only publish a versioned release after real installer smoke test, update and rollback tests, and an authorized payload audit pass. Keep preview tags outside crownlab-preview-v* to avoid selecting UI-only ZIP as a full installer.

Main and the existing desktop installation are unchanged by this branch.
