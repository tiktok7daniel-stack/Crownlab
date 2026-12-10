# Crownlab 8.1.0 release candidate gate

The current branch is not a production auto-updater. This review adds an actual child-process startup/health handshake and rollback test on disposable data, and builds a real 8.1.0 installation candidate from the exact published dev.2 baseline. The candidate uses the rebuilt web dist, the updated release-discovery backend, the version file and branded launcher. CI downloads the private baseline using its scoped job token and verifies the known SHA-256 and length before installing it on the runner. The candidate installer is tested in a separate empty directory and does not overwrite dev.2.

The new installer is intentionally not published by this workflow. The production trust root, real authenticated client session and protected signing process are not yet provisioned. The updater is still read-only in the application, so neither the candidate nor a green CI result implies live auto-install or restart works. Only the UI-delta scope is supported by the signed staging library; runtime/backend changes still require a separately reviewed package. The process test runs a local authored fixture, never the game or automation. 

## Owner action

Create an environment named crownlab-release in GitHub Settings > Environments; restrict deployment branches and configure required reviewers if the repository plan supports them. Do not put a private key, passphrase or token in source, chat or a release. The connector cannot create or inspect signing credentials. Generate an encrypted Ed25519 key locally using source/scripts/create_release_key.py with Python + cryptography, outside any Git worktree. Keep the private key encrypted and offline until a protected signing workflow is reviewed. Only the public PEM and SHA-256 fingerprint are needed to pin the trusted key in the bootstrap. Production signing and Authenticode are distinct; a Windows-trusted EXE requires an authorized code-signing certificate. Automatic installation must remain disabled until a durable transaction/recovery design, actual GUI health handshake, and authenticated signed update from the exact installed base have passed end-to-end testing. 

To create the key on a trusted PC after downloading and reviewing the script:
`py -3 -m pip install "cryptography>=44,<48"`
`py -3 create_release_key.py --out "$env:USERPROFILE\CrownlabSigning"`
The output folder must not already exist. Keep it private. Do not upload it wholesale.
