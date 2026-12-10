"""Pure validation for Crownlab's private GitHub preview distribution.

No network, credential handling, file replacement, or execution. A successful
validation is not a signature check and does not authorize an installation.
"""
import re
from dataclasses import dataclass

REPO = "tiktok7daniel-stack/Crownlab"
CHANNEL = "preview"
PREFIX = "crownlab-preview-v"
SETUP = "Crownlab-Setup.exe"
MANIFEST = "crownlab-update.json"
MAX_SETUP_BYTES = 8 * 1024**3
MAX_MANIFEST_BYTES = 64 * 1024


def version_tuple(value):
    if not isinstance(value, str) or not re.fullmatch(r"(?:0|[1-9][0-9]{0,8})\.(?:0|[1-9][0-9]{0,8})\.(?:0|[1-9][0-9]{0,8})", value):
        raise ValueError("Expected a numeric major.minor.patch version")
    return tuple(map(int, value.split(".")))


def positive_int(value, limit):
    if type(value) is not int or not 1 <= value <= limit:
        raise ValueError("Invalid asset size or identifier")
    return value


@dataclass(frozen=True)
class Asset:
    id: int
    size: int

    @property
    def api_url(self):
        return f"https://api.github.com/repos/{REPO}/releases/assets/{self.id}"


@dataclass(frozen=True)
class Candidate:
    version: str
    setup: Asset
    manifest: Asset


def asset(assets, name, maximum):
    matches = [a for a in assets if isinstance(a, dict) and a.get("name") == name]
    if len(matches) != 1 or matches[0].get("state") != "uploaded":
        raise ValueError(f"Expected exactly one uploaded {name}")
    item = matches[0]
    return Asset(positive_int(item.get("id"), 2**63 - 1), positive_int(item.get("size"), maximum))


def select_release(releases, installed):
    """Choose newest eligible preview; refuse a malformed newest release."""
    current = version_tuple(installed)
    eligible = []
    for release in releases:
        if not isinstance(release, dict) or release.get("draft") is not False or release.get("prerelease") is not True:
            continue
        tag = release.get("tag_name")
        if not isinstance(tag, str) or not tag.startswith(PREFIX):
            continue
        v = tag[len(PREFIX):]
        try:
            parsed = version_tuple(v)
        except ValueError:
            continue
        if parsed > current:
            eligible.append((parsed, v, release))
    if not eligible:
        return None
    newest = max(item[0] for item in eligible)
    matches = [item for item in eligible if item[0] == newest]
    if len(matches) != 1:
        raise ValueError("Ambiguous preview version")
    _, v, release = matches[0]
    assets = release.get("assets")
    if not isinstance(assets, list):
        raise ValueError("Invalid release assets")
    setup = asset(assets, SETUP, MAX_SETUP_BYTES)
    manifest = asset(assets, MANIFEST, MAX_MANIFEST_BYTES)
    if setup.id == manifest.id:
        raise ValueError("Duplicate asset ID")
    return Candidate(v, setup, manifest)


def validate_manifest(candidate, data):
    """Return expected SHA-256; a trusted signature is still mandatory."""
    if not isinstance(data, dict) or type(data.get("schema")) is not int or data["schema"] != 1:
        raise ValueError("Unsupported update manifest")
    expected = {"repository": REPO, "channel": CHANNEL, "version": candidate.version,
                "file": SETUP, "size": candidate.setup.size}
    if any(type(data.get(k)) is not type(v) or data[k] != v for k, v in expected.items()):
        raise ValueError("Manifest does not match release asset")
    commit, digest = data.get("commit"), data.get("sha256")
    if not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("Invalid source commit")
    if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise ValueError("Invalid SHA-256")
    return digest
