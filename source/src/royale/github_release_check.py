"""Read-only authenticated Crownlab release discovery, independent of local Git.
Never downloads or executes release assets. Automatic installation needs a
separate verified updater, a trusted signer and rollback tests.
"""
import json
import os
import re
import subprocess
from pathlib import Path

REPO = "tiktok7daniel-stack/Crownlab"
RELEASES_URL = "https://github.com/" + REPO + "/releases"
VERSION = re.compile(r"v(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})(?:\.(0|[1-9][0-9]{0,8}))?(?:-dev\.(0|[1-9][0-9]{0,5}))?")
MAX_ASSET = 2 * 1024**3 - 1
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

def version_tuple(tag):
    m = VERSION.fullmatch(tag) if isinstance(tag, str) else None
    if not m:
        raise ValueError("Invalid preview version")
    major, minor, patch, build, preview = m.groups()
    return (int(major), int(minor), int(patch), int(build or 0), int(preview) if preview is not None else 1000000)

def select_release(releases, installed):
    current = version_tuple(installed)
    if not isinstance(releases, list):
        raise ValueError("Unexpected release list")
    candidates = []
    for item in releases:
        if not isinstance(item, dict) or item.get("draft") is not False:
            continue
        tag = item.get("tag_name")
        try:
            key = version_tuple(tag)
        except ValueError:
            continue
        if item.get("prerelease") is not ("-dev." in tag):
            continue
        if key > current:
            candidates.append((key, item))
    if not candidates:
        return None
    newest = max(k for k, _ in candidates)
    matches = [r for k, r in candidates if k == newest]
    if len(matches) != 1:
        raise ValueError("Ambiguous preview version")
    release = matches[0]
    assets = release.get("assets")
    if not isinstance(assets, list):
        raise ValueError("Invalid release assets")
    setups = [a for a in assets if isinstance(a, dict) and a.get("name") == "Crownlab-Setup.exe"]
    if len(setups) != 1:
        raise ValueError("No unique installer for newest preview")
    asset = setups[0]
    size = asset.get("size")
    digest = asset.get("digest")
    if asset.get("state") != "uploaded" or type(size) is not int or not 1 <= size <= MAX_ASSET:
        raise ValueError("Incomplete installer")
    if not isinstance(digest, str) or not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
        raise ValueError("Installer SHA-256 metadata unavailable")
    return {"release": release["tag_name"], "size": size, "sha256": digest[7:]}

def installed_release(info):
    tag = info.get("release_tag") or info.get("preview_release")
    if tag is None:
        # Legacy package metadata does not uniquely identify a published release.
        return None
    version_tuple(tag)
    return tag

def gh_path():
    # Do not execute a binary from the application folder or working directory.
    for key in ("ProgramFiles", "ProgramW6432", "ProgramFiles(x86)"):
        root = os.environ.get(key)
        if root:
            p = Path(root) / "GitHub CLI" / "gh.exe"
            if p.is_file():
                return p
    return None

def list_releases():
    gh = gh_path()
    if gh is None:
        raise RuntimeError("GitHub CLI is not installed. Open GitHub Releases or install GitHub CLI and sign in.")
    env = dict(os.environ)
    for k in ("GH_TOKEN", "GITHUB_TOKEN", "GH_ENTERPRISE_TOKEN", "GITHUB_ENTERPRISE_TOKEN", "GH_DEBUG"):
        env.pop(k, None)
    env.update(GH_HOST="github.com", GH_PROMPT_DISABLED="1", GH_NO_UPDATE_NOTIFIER="1",
               GH_NO_EXTENSION_UPDATE_NOTIFIER="1", GIT_TERMINAL_PROMPT="0")
    result = subprocess.run([str(gh), "api", "--hostname", "github.com", f"repos/{REPO}/releases?per_page=100"],
                            capture_output=True, timeout=15, env=env, cwd=str(gh.parent),
                            creationflags=NO_WINDOW)
    if result.returncode:
        # No stderr is returned to the frontend: it can include sensitive diagnostics.
        raise RuntimeError("GitHub access unavailable. Sign in with an authorized account using gh auth login --hostname github.com.")
    if len(result.stdout) > 8 * 1024**2:
        raise ValueError("Release response too large")
    return json.loads(result.stdout)

def status(info, fetch=list_releases, allow_apply=False):
    out = {"packaged": True, "channel": "github-preview", "available": False,
           "rebuild": False, "auto_apply": False, "remote_available": False,
           "releases_url": RELEASES_URL, "check_state": "unknown"}
    try:
        tag = installed_release(info)
        out["version"] = tag or info.get("version")
        if tag is None:
            return {**out, "why": "Installed release identity is unknown. Use a versioned bootstrap package.", "check_state": "identity_unknown"}
        releases = fetch()
        candidate = select_release(releases, tag)
        if candidate is None:
            return {**out, "check_state": "current", "why": "No newer eligible preview found."}
        if allow_apply:
            from royale.signed_setup_download import candidate as signed_candidate
            try:
                signed_candidate(releases,tag,candidate["release"])
                return {**out,"check_state":"update_available","remote_available":True,"auto_apply":True,
                        "new_version":candidate["release"],"download_size":candidate["size"],
                        "why":"Signed release assets available. Confirm to close, verify, install and restart."}
            except ValueError:
                pass
        return {**out, "check_state": "update_available", "remote_available": True,
                "new_version": candidate["release"], "download_size": candidate["size"],
                "sha256": candidate["sha256"],
                "why": "A newer preview exists. Automatic installation is not enabled; open GitHub Releases."}
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as e:
        return {**out, "check_state": "unavailable", "why": str(e) if isinstance(e, RuntimeError) else "Could not verify release metadata or reach GitHub."}
