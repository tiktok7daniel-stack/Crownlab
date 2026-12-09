# RoyaleFish 16.635 offline profile

## Source availability audit

The original repository copiaOriginal/clash at revision 385396be1b003fb7c3bb551eb5a1bc545adbac31 exposes its README and NOTICE, but requests for the documented framework patch, config and two model paths returned 404 through the GitHub connector. This does not prove that the files have been permanently removed.

The existing account-owned public repository https://github.com/tiktok7daniel-stack/RoyaleFish at revision cc887c53fba4e440b15c4af4fa81583c5b226137 exposes the framework patch, config, Apache-2.0 LICENSE and NOTICE. Requests for both model paths returned binary decoding errors rather than 404. The model bytes, card-data directory contents and training provenance still need local inspection. No changes were made to that public repository.

## Prepare a separate checkout

Run from the private project root:

```powershell
py -3.12 scripts/royalefish_preflight.py --checkout
```

This clones the account-owned candidate source into upstream/royalefish, pins its exact revision, and reports file presence, size, SHA-256, Git LFS pointer status and a basic card-data directory check. Existing checkouts are never overwritten. The report does not verify hashes against an independent publisher manifest. No native engine changes, dependency installation or model deserialization are performed.

## Runtime gate

RoyaleFish is explicitly an offline research project. Its 16.635 models require corresponding card ordering, semantic tables and a compatible offline engine supplied separately. Do not load them into the existing 15.535 FirstLight runtime. The original interface and its pinned source remain unchanged. Actual model loading, card-data schema compatibility, engine identity and offline match execution are not verified. A source-inventory pass is not a runtime pass.

Use the original license and notices with any later import. Keep proprietary game assets, credentials, and runtime outputs out of Git.
