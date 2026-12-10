# Setup and settings completion review

Base: b15bd7b9f07364df74f36420ff3f65e8e59405a4. Separate review branch, not main or an approved installer.

- Reference tab structure: Game setup, Playing, AFK breaks, Emotes, Hotkeys; retain Settings and Devices. Two-column checklist above the detail panel. Reuse existing Playing and Hotkeys components; existing unsupported play options remain marked unavailable.
- AFK tab is an explicitly manual local break clock; Emotes shows manual-only status. No automated gameplay, anti-detection, memory integration, root enablement, or automated emotes. No hidden control or fake success.
- Guided setup manual stops show the actual step and message rather than generic failure. Device opening and locate/save return explicit acknowledgements; ordinary setup mutations reject malformed or unconfirmed responses.
- Display recommendations remain 720x1280/240. Validate the same configuration bounds in setup and apply. Reference's 1080x1920/270 is within those bounds, not a proven runtime profile. Report host hypervisor presence without changing Hyper-V; root and RAM remain read-only.
- Game health: package metadata, foreground status and latest recognizable Android ApplicationExitInfo for the exact process, no raw trace or logs. Historical exit is not proof of current crash; missing/unsupported records stay unknown. Manual recovery guidance, no automatic game relaunch. Android format: https://developer.android.com/reference/android/app/ApplicationExitInfo and AOSP source. Versions screen no longer claims success for an absent version.
- New synthetic Python and TypeScript contracts and browser tab test. CI runs on the review branch; existing installer gates unchanged. Visual reference parity and real Windows/MuMu/Qt operation require actual validation. No approval of assets, installer, release or native runtime is asserted.
