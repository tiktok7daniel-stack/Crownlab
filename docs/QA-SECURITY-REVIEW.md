# Security review — initial scope

Baseline 865b34d340de5b1e2cb3b7c1f1d6d5542e8dd0bb. This review records code evidence, not an exploit attempt or full dependency audit.

- Positive controls observed: Core CI uses contents: read, masks encoded authorization and removes environment credentials after checkout; source staging rejects links/nonregular archive members, checks SHA-256, rejects certain sensitive filenames and unresolved Git LFS pointers. Installer uses lowest privileges and refuses a nonempty destination.
- Gaps: action references in crownlab-source-build.yml are mutable major-version tags, not immutable SHAs. Pin reviewed commits and automate controlled updates. Filename-based secret detection is not a content or history scan. Run a redacted secret scanner against the distributed tree and relevant history; never print values.
- QA-004: Windows path validation does not explicitly reject reserved device aliases. Independent verifier rejects those, alternate data streams, case-fold collisions, symlinks/reparse points, wrong manifest identity and unexpected files.
- QA-006: legacy source updater uses an unsigned branch archive and per-file replacement. Treat its reachability as an investigation and release gate; do not execute it against production data.
- Signing, package authenticity, key management, revocation, downgrade/replay prevention, trusted rollback, dependency CVEs and actual shipped secrets: NOT TESTED. No secrets extracted or shown. Independent manifest comparison requires an externally trusted expected manifest and establishes integrity only.
- Acceptance requires a signed installer and update metadata, independently verified trust chain and hashes, negative tamper/wrong signer/wrong version cases, safe rollback, no secrets in output, immutable dependency and CI provenance.

## Phase II security follow-up

QA-013 is a deployment-verifier availability/integrity gate: malformed script must be fixed and parsed before use; no Authenticode result obtained. QA-011 is strict readiness schema validation (no identity bypass proven). QA-012 malformed metadata handling is a fail-closed error-contract issue. Agent 04's reporting/backup/environment scripts have useful safeguards but actual ACLs, signatures, reparse behavior and system compatibility are NOT TESTED. Local fixed disk does not exclude sync software; use private nonsynced folders for sensitive backup. No secret values read or logged. Full dependency CVE scan and actual release signature verification remain open. See QA-PHASE2-DEPLOYMENT-REVIEW.md.

### Signing follow-up

Pinned source uses owner public-key fingerprint validation, Ed25519 canonical metadata verification, bounded downloads, asset size and SHA-256 validation, and signature recheck before staging. Synthetic key tests for canonical encoding, repository scope and integer size succeeded. These are isolated contract tests, not actual release trust or Authenticode validation. QA-015 records the missing extracted-tree manifest gate; signed installer bytes alone do not prove installed tree identity. No owner private key accessed.

### Latest-fix checkpoint

Agent 04 verified parser and negative hash/unsigned review, malformed pointer/privacy, ACL and backup fixtures on actual Windows hosted CI at 5416d184266347c889c098ebdbc0b52e49dedb2c (17/17 each shell); identical tool blobs at f93e53bd904158569e86e2a7fddae14c4fcfcbfd. Positive production Authenticode, actual installer, update/rollback, real backup restoration and dependency CVEs remain NOT TESTED. Core path validation regression now PASS on isolated function from 8a1b8dd12059366bb6cee11f7784c1ca1851c13f; no claim all archive or filesystem edge cases pass. Do not waive cryptographic or hash checks to resolve the current wheel availability failure.
