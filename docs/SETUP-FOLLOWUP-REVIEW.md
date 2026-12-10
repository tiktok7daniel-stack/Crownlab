# Setup follow-up review, December 10

Base: 7bb4ffb. The prior review branch and restore point are retained.

Changes: handle missing/changing ADB endpoints as not ready; refresh the selected VM identity before each inspection command; abort on identity change rather than retrying another VM; preserve UI state only for the current account and apply check snapshots on the GUI thread. Add selected-device setup orchestration and explicit links to official MuMu download and Android preparation documentation. The wizard stops for device selection, settings confirmation and other manual steps. It does not silently install binaries or enable privileges. Refine the layout, labels, progress, selected rows, and display comparison table based on the provided screenshots. Keep Crownlab assets and default 720x1280/240 DPI rather than asserting the reference settings are compatible. No unverified external assets, observer tools or game interaction added.

Startup: fix a readiness-write retry defect and do not consume the readiness state until it is actually written; capture child console output while keeping the window hidden. This improves real diagnostics; it does not prove the user's earlier supervisor failure had this cause. Collect actual logs from the installed build if it fails. Add four isolated MuMu contract tests and two startup status tests to CI.

Official docs: https://www.mumuplayer.com/download/ and https://www.mumuplayer.com/help/win/how-to-upgrade-mumuplayer.html. The latter documents a user-visible version upgrade with backup. No verified Windows device creation/installer automation interface was established. Reference archive was not attached to this turn and library title search did not return the RAR; internal source parity unverified. No privileged operations or unverified third-party code imported.

Release remains unsigned and auto_apply=false. Real MuMu 12/15, actual desktop startup, visual screenshots, migration and signed two-version end-to-end update validation are still mandatory. Do not mark the candidate production ready.
