# Phase III — private review delivery without Actions artifacts

This is an operator procedure, not authorization to create a tag or upload a package. Repository confirmed private. Preserve old drafts; never publish, edit billing, change privacy or delete anything.

## Evidence and route selection

Historical run [48535693565](https://github.com/tiktok7daniel-stack/Crownlab/actions/runs/48535693565), job 149114333436: storage quota rejection at artifact upload; prior blocker report records HTTP 403 Resource not accessible by integration on release creation despite contents: write. The exact current account quota and token policy are not available. Existing old review drafts are not the current approved fresh-source candidate. Core snapshot d8b51c61a28e6f58e5f072f030ce88c5c36819f3 had no committed Windows runtime lock when checked. No current candidate was downloaded.

Preferred path: authorized owner creates exact lightweight review tag; approved build job uploads directly to a private draft from the same runner before it is destroyed, independent of Actions artifacts. Agent 01 owns build workflow. Do not copy old executable or assume failed artifact upload left downloadable bytes. Separate handoff: approved local build and owner upload using the script below. Never automatically fall back to a public release or external destination.

## Owner steps — exact authorization, one candidate

1. Obtain the exact integrated 40-character commit, approved build job, trusted final installer SHA-256 and BUILD-MANIFEST.json SHA-256 from Agent 01, version, and Agent 03's acceptance scope. Confirm that the commit is already in Crownlab and its package manifest matches. For signed candidate, obtain independent approved signer thumbprint; a review draft is not release approval. Require asset <2 GiB. If only unsigned review exists, label it accordingly.
2. On trusted Windows owner machine with authorized Git and GitHub CLI, use an existing Crownlab clone and confirm origin is exactly the private repo. Do not log tokens. Example after replacing placeholders:
```powershell
$sha = '<APPROVED_FULL_SHA>'
$version = '8.1.0'
$tag = "review-$version-$($sha.Substring(0,12))-r1"
git remote get-url origin
git fetch --no-tags origin $sha
if ((git rev-parse FETCH_HEAD) -ne $sha) { throw 'Target mismatch' }
git ls-remote origin "refs/tags/$tag"
# If tag exists, STOP; use a different approved unique suffix. No force.
git push origin "${sha}:refs/tags/$tag"
git ls-remote origin "refs/tags/$tag"
# Require exactly the expected SHA, not main or an arbitrary substitute.
```
3. In a trusted local folder put exactly Crownlab-Setup.exe and BUILD-MANIFEST.json from the approved build; keep hashes separately, for example signed build evidence or trusted job summary. Script Plan validates byte hashes and manifest identity without network.
```powershell
$delivery = @{
  Tag=$tag; Commit=$sha; Version=$version
  Directory='C:\QA\approved-candidate'
  InstallerSha256='<TRUSTED_FINAL_INSTALLER_SHA256>'
  ManifestSha256='<TRUSTED_BUILD_MANIFEST_SHA256>'
}
& .\source\scripts\deployment\review-delivery.ps1 @delivery
& .\source\scripts\deployment\review-delivery.ps1 @delivery -Mode Upload -OwnerApproved
```
Upload requires existing matching remote lightweight tag and private repo, creates only new draft prerelease with two assets, never edits or overwrites. If failure/partial draft occurs, preserve it and inspect privately; create a separately authorized unique tag/draft for retry, no cleanup or clobber. No release publishing command is included.
4. Authorized reviewer in separate authenticated session (owner/collaborator allowed to access drafts) receives both expected hashes through independently trusted channel, reuses same parameters with a NEW Directory, runs -Mode Download -OwnerApproved. It confirms draft/tag before and after, downloads and compares both files. Then independently verify Authenticode using verify-installer.ps1 (or explicit approved unsigned review), and Agent 03's full installed-tree verifier. No installation by delivery tool.
5. For in-job upload (Agent 01): provide approved tag and hashes from reviewed build; run same upload script in a dedicated explicit review job/step with approved repository authorization and existing tag; output only commit/hash/bytes/draft URL in summary; do not rely on upload-artifact. Existing tag route does not guarantee 403 goes away. No change to Core workflow made here. Do not grant global write; owner reviews token authorization, required workflow permissions, tag rules and protected environments. Do not paste credentials.

If HTTP 403 persists, owner inspects [Actions settings](https://github.com/tiktok7daniel-stack/Crownlab/settings/actions), [installed apps](https://github.com/settings/installations), and actual failed response status and X-Accepted-GitHub-Permissions header only; escalate with request ID to GitHub support. Check [account billing](https://github.com/settings/billing) for Actions storage, plan and budget. No inference that account usage is fixed merely because repo artifacts are absent. Do not modify settings or billing to retry without approval.

Alternatives: locally build the same pinned source with reviewed lock and manifest and hand off via an owner-approved private encrypted transfer/shared drive with access limited to named reviewers, independently verify both hashes and signing; alternatively owner-controlled private storage with scoped expiring download, no public link. If size exceeds per-file release limit, use an approved private transfer, not unimplemented split-update format. No data transferred to external storage here.

Refs: https://docs.github.com/en/rest/releases/releases ; https://docs.github.com/en/rest/releases/assets ; https://cli.github.com/manual/gh_release_create ; https://cli.github.com/manual/gh_release_download ; https://docs.github.com/en/billing/concepts/product-billing/github-actions .

The upload script now lists existing releases with an authenticated read before create and refuses an already-used tag; it does not edit existing drafts. Optional -GhExe selects an explicitly trusted installed CLI executable (only the synthetic CI tests use a fake CLI). A successful mocked transfer is not proof of actual GitHub network delivery.
