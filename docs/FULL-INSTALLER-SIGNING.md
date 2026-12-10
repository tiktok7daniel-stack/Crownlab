# Full Windows installer signature review

The detached signature covers exact installer bytes, size, repository, version, and scope. It is not Authenticode and does not eliminate Windows SmartScreen prompts. Sign only an independently reviewed candidate. The owner must first rotate the disclosed encryption passphrase and keep the private key local. If key bytes may have been exposed, rotate the keypair.

From source/scripts, set PYTHONPATH to the absolute source/src directory and run signed_setup.py sign with --setup, --tag, --folder (a new output directory), and --key (local encrypted PEM). Verify with signed_setup.py verify and the same setup, tag, and folder. A wrong key, wrong version or modified binary fails. CI tests disposable keys; no production key is used.

The private review artifact is optional because GitHub storage quotas can prevent upload. It is unsigned and is not a stable release. The installed candidate includes the pinned public material, not a fully implemented automatic updater. Production requires genuine Windows launch/health validation, transaction recovery, rollback, private release authorization, protected publication and a verified signed full package.
