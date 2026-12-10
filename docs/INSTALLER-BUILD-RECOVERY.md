# Installer build recovery

Run 48517316357 reached installed-runtime trust verification but failed with ModuleNotFoundError: cryptography. The candidate builder now installs pinned cryptography 47.0.0 using the bundled Python and runs a local Ed25519 self-test before repackaging. Installed runtime still verifies the owner public key.

Prior artifact listing was empty even after a successful review run. If the artifact action fails, a verified installer candidate can be retained as a unique private draft review release instead. The workflow needs contents: write for this narrow retention purpose; it only creates a draft after installation and runtime checks succeed, checks the repository is private, and does not publish any release. The draft is unsigned and must never be treated as a final installer. GitHub Actions permissions and storage limits can still block retention.

Owner passphrase rotation succeeded locally per the owner's output. Production signing must remain on the owner PC, and automatic application and genuine Windows launch/rollback are not yet enabled.
