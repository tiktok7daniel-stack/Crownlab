# Crownlab 8.1.0 — integration review (not production approved)

Main remains at d2dac7151e1c952af9be0be3f18fd022e27cd712. Review branch: codex/integration-8.1.0.

Pinned source heads:
- Core: d8b51c61a28e6f58e5f072f030ce88c5c36819f3 (17 changed paths relative to shared baseline).
- UI: 646d24414f63f50d946c96b4e55020dc29b77272 (38 paths).
- QA: d06595c3c042df71849d89cc179cab5db5c8c964 (20 paths).
- Deployment: f93e53bd904158569e86e2a7fddae14c4fcfcbfd (13 paths).

Shared baseline 865b34d340de5b1e2cb3b7c1f1d6d5542e8dd0bb. Each branch was ahead of that baseline, with no overlapping changed paths, deletions or renames in these snapshots. Three merge commits imported exact Git blobs and retained each branch as an additional parent. Last merge: dc861d87f0958321ce343cd50e27299e0d77a327. This establishes file-level combination only, not behavioral compatibility. Later agent commits are not included until reviewed.

The integration workflow uses exact committed source, builds frontend, stages source, runs browser smoke, integrated UI and independent QA tests (including Phase III), and isolated deployment fixtures on Windows. The test-only signature dependency is not a reviewed runtime lock. No artifacts or production releases are published on this push. Runtime lock resolution continues on Core; integrated installer construction requires a reviewed lock. Visual comparison, native Windows/Qt/MuMu acceptance, signed installer/update and rollback remain separate gates.

Known blockers: Core run 48552172733 built the pinned ADB wheel reproducibly but failed on pyminitouch; reviewed lock and installer absent. UI run 48551140910 passed 15/15 responsive checks but had 3 visual differences and exhausted artifact storage. QA-006 and QA-015 require resolution. Final integration acceptance remains pending. Do not promote main or auto-apply until the required gates are satisfied. No production authorization is asserted by this merge.
