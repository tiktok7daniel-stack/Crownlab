# Owner public verification key

The owner supplied the public Ed25519 PEM and SHA-256 fingerprint on 2026-12-10. The key is pinned in src/royale/release_trust.py and checked by CI. The private key remains on the owner's device. The owner accidentally disclosed its encryption passphrase in chat; re-encrypt the private key locally with a new undisclosed passphrase before using it. If the private key itself might have been exposed, generate a fresh keypair instead.

This commit pins public material in development source only. It does not publish an installer, activate automatic installation, provision GitHub secrets, or demonstrate possession of the private key. The installer candidate still has its previous read-only update behavior. Future production signing requires an owner-controlled signing step and a reviewed workflow on main. Never use a key supplied by a downloaded update as its trust root.
