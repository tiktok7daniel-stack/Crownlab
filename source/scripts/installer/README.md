# Crownlab installer staging

This folder defines the per-user Windows preview installer (Inno Setup 6).
It requires a reviewed distribution staging folder with Crownlab.exe,
PACKAGE.json, app/, runtime/python/ and LICENSES/. It does not fetch files,
start the app, embed credentials, launch an emulator, or publish a release.
The installer refuses non-empty destinations. Existing installations are not
upgraded by this initial installer; a verified update mechanism must handle that.

Run smoke.ps1 on a disposable Windows machine with Inno Setup 6 to compile and
install a synthetic fixture, check file contents and test overwrite refusal.
The fixture is not a real Crownlab package and must never be published.

Production build remains blocked pending a complete audited distribution
payload, dependency and license review, actual desktop smoke tests, signature
verification and an authenticated release distribution design. The GitHub
repository is private; never embed a shared access token.
