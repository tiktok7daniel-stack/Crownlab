"""The LarryZero LIVE OBS overlay pack (Streamer Mode, docs/STREAMER-MODE.md): install, repair and check.

The pack ships inside the app (runtime/stream-overlay/LarryZero-LIVE.zip, pinned by PACK_SHA256 and listed in the
payload's bundle-manifest.json), so installing works offline. It is unpacked to one stable, per-user folder the
launcher owns, outside the worker folder that updates replace:

    %LOCALAPPDATA%\\com.royalemind.desktop\\stream-overlay\\LarryZero LIVE\\
        LarryZero LIVE.lua
        assets\\*.png, *.jpg
        install.json          (what was installed: the pack's SHA-256 and every file's SHA-256)

The Lua script loads its art from assets/ next to itself (script_path()), so the two always stay together. Installing
again updates the bundled files in place and preserves the script path OBS already knows.
OBS keeps its scripts inside each scene collection's JSON, and the
launcher never edits OBS settings or scenes; the player adds the script once in OBS (Tools > Scripts > +). No
administrator rights are needed: everything is under the user's own LocalAppData.
"""
import hashlib
import io
import json
import os
import tempfile
import time
import zipfile
from pathlib import Path, PurePosixPath

from .install_config import ROOT
from .platform_os import IS_WINDOWS, lock_file, unlock_file

PACK_NAME = 'LarryZero LIVE'
PACK_FILE = 'LarryZero-LIVE.zip'
# The current pack (royalemind.com's Stream Overlay download), checked before anything is unpacked.
PACK_SHA256 = '28e5c85fae39a81644b8564e8b7ba23efa7c4667ef712a2f0f4356c756ec46ee'
SCRIPT = 'LarryZero LIVE.lua'
REQUIRED = (SCRIPT, 'assets/card.jpg', 'assets/privacy.jpg', 'assets/lobby.png', 'assets/lobby-wide.png',
            'assets/player-ribbon.png', 'assets/opponent-ribbon.png', 'assets/opponent.png', 'assets/alias.png')
ALLOWED_SUFFIXES = ('.lua', '.png', '.jpg')
MAX_FILE_BYTES = 8 * 1024 * 1024
MAX_FILES = 64
RECORD = 'install.json'


class OverlayError(Exception):
    def __init__(self, code, message):
        self.code, self.message = code, message
        super().__init__(message)


def bundled_pack():
    return Path(os.environ.get('ROYALMIND_OVERLAY_PACK') or ROOT / 'runtime' / 'stream-overlay' / PACK_FILE)


def install_dir():
    """The one folder the pack lives in for this Windows user (LocalAppData, beside the launcher's own data)."""
    override = os.environ.get('ROYALMIND_OVERLAY_DIR')
    if override:
        return Path(override)
    base = os.environ.get('LOCALAPPDATA') or str(Path.home() / 'AppData' / 'Local')
    return Path(base) / 'com.royalemind.desktop' / 'stream-overlay' / PACK_NAME


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def read_pack(path=None):
    """{relative name: bytes} of the pinned pack, after its SHA-256 and every entry's name, type and size check."""
    path = Path(path or bundled_pack())
    try:
        raw = path.read_bytes()
    except OSError:
        raise OverlayError('pack_missing', 'The overlay pack is missing from this install. Reinstall RoyaleMind.') from None
    if _sha(raw) != PACK_SHA256:
        raise OverlayError('pack_damaged', 'The overlay pack in this install is damaged. Reinstall RoyaleMind.')
    files = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as pack:
        entries = [e for e in pack.infolist() if not e.is_dir()]
        if len(entries) > MAX_FILES:
            raise OverlayError('pack_damaged', 'The overlay pack has unexpected files.')
        for entry in entries:
            name = PurePosixPath(entry.filename)
            if (name.is_absolute() or '..' in name.parts or '\\' in entry.filename or ':' in entry.filename
                    or name.suffix.lower() not in ALLOWED_SUFFIXES or entry.file_size > MAX_FILE_BYTES
                    or (entry.external_attr >> 16) & 0o170000 == 0o120000):         # no symlinks
                raise OverlayError('pack_damaged', 'The overlay pack has unexpected files.')
            files[name.as_posix()] = pack.read(entry)
    missing = [n for n in REQUIRED if n not in files]
    if missing:
        raise OverlayError('pack_damaged', 'The overlay pack is incomplete.')
    return files


def _write_tree(folder, files):
    for name, data in files.items():
        target = folder.joinpath(*PurePosixPath(name).parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    record = dict(pack=PACK_FILE, pack_sha256=PACK_SHA256, installed_at=time.time(),
                  files={n: _sha(d) for n, d in sorted(files.items())})
    (folder / RECORD).write_text(json.dumps(record, indent=2), encoding='utf-8')


def install(target=None, pack=None):
    """Repair the managed files in place; OBS always sees the same script path."""
    target = Path(target or install_dir())
    files = read_pack(pack)
    try:
        target.mkdir(parents=True, exist_ok=True)
        with (target / '.install.lock').open('a+b') as guard:
            try:
                lock_file(guard)
            except OSError:
                raise OverlayError('busy', 'An overlay installation is already running. Try again in a moment.') from None
            try:
                with tempfile.TemporaryDirectory(dir=target, prefix='.install-') as work:
                    staged = Path(work)
                    _write_tree(staged, files)
                    # Publish artwork first, the script next, and the completion record last.
                    names = [name for name in files if name != SCRIPT] + [SCRIPT, RECORD]
                    for name in names:
                        dest = target / name
                        if name in files and dest.is_file() and dest.read_bytes() == files[name]:
                            continue
                        dest.parent.mkdir(parents=True, exist_ok=True)
                        try:
                            os.replace(staged / name, dest)
                        except PermissionError:
                            raise OverlayError('in_use', f'{dest.name} is in use. Close OBS and press Repair again.') from None
                result = status(target, pack)
                if not result['verified']:
                    raise OverlayError('verify_failed', 'Could not verify the installed files. Try Repair.')
                return result
            finally:
                unlock_file(guard)
    except OSError as error:
        raise OverlayError('not_writable', f'Could not write the overlay to {target}: {error.strerror or error}') from None


def status(target=None, pack=None):
    """What is installed: {installed, verified, path, scriptPath, assetsPath, files, problem, packPresent, obs}.
    verified: every file the pinned pack has is there with its exact bytes (and nothing is missing)."""
    target = Path(target or install_dir())
    script = target / SCRIPT
    out = dict(installed=False, verified=False, path=str(target), scriptPath=str(script), assetsPath=str(target / 'assets'),
               files=0, problem=None, packPresent=True, installedAt=None, obs=obs_found(), supported=IS_WINDOWS)
    try:
        expected = {n: _sha(d) for n, d in read_pack(pack).items()}
    except OverlayError as error:
        out.update(packPresent=False, problem=error.message)
        expected = None
    if not script.is_file():
        return out
    out['installed'] = True
    try:
        record = json.loads((target / RECORD).read_text(encoding='utf-8'))
        out['installedAt'] = record.get('installed_at') if isinstance(record, dict) else None
    except (OSError, ValueError):
        record = None
    if expected is None:
        return out
    bad = []
    for name, digest in expected.items():
        path = target.joinpath(*PurePosixPath(name).parts)
        try:
            if _sha(path.read_bytes()) != digest:
                bad.append(name)
        except OSError:
            bad.append(name)
    out['files'] = len(expected) - len(bad)
    if bad:
        out['problem'] = f'{len(bad)} overlay file(s) are missing or changed. Press Repair.'
    elif not isinstance(record, dict) or record.get('pack_sha256') != PACK_SHA256:
        out['problem'] = 'This overlay is from another version. Press Repair to update it.'
    else:
        out['verified'] = True
    return out


def obs_found():
    """Whether OBS Studio looks installed for this user (only the usual places; never required)."""
    if not IS_WINDOWS:
        return None
    places = [os.environ.get('ProgramFiles', r'C:\Program Files'), os.environ.get('ProgramFiles(x86)', ''),
              os.environ.get('LOCALAPPDATA', '')]
    for base in filter(None, places):
        for rel in (r'obs-studio\bin\64bit\obs64.exe', r'Programs\obs-studio\bin\64bit\obs64.exe'):
            if Path(base, rel).is_file():
                return True
    appdata = os.environ.get('APPDATA')
    return bool(appdata and Path(appdata, 'obs-studio').is_dir())
