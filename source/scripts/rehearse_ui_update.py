"""Offline patch rehearsal for Crownlab UI. No network, execution or installed-app changes.

The input must be two reviewed dist directories and the delta created from them.
The target digest is derived from the independent reviewed target, NOT trusted
from the archive. This is a build/test utility, not a production updater.
"""
from pathlib import Path
import tempfile
import shutil
from incremental_ui import snapshot, plan, verify

def copy_reviewed(root, output, expected):
    output.mkdir()
    for name in sorted(expected):
        src = root / name
        dest = output / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)
    if snapshot(output) != expected:
        raise ValueError("Copied tree failed verification")

def rehearse(old_dir, new_dir, archive, *, fail_health=False):
    """Apply and roll back in a fresh disposable workspace, never on a real app."""
    old, new = Path(old_dir).resolve(), Path(new_dir).resolve()
    old_map, new_map = snapshot(old), snapshot(new)
    expected = plan(old_map, new_map)
    if verify(old, new, archive) != expected:
        raise ValueError("Delta verification failed")
    from zipfile import ZipFile
    with tempfile.TemporaryDirectory(prefix="crownlab-delta-rehearsal-") as folder:
        root = Path(folder)
        active, staged, backup = root/"active", root/"staged", root/"backup"
        copy_reviewed(old, active, old_map)
        copy_reviewed(old, staged, old_map)
        for name in expected["removed"]:
            (staged/name).unlink()
        # Clear empty directories, including file-to-directory transitions.
        for path in sorted(staged.rglob("*"), key=lambda p: len(p.parts), reverse=True):
            if path.is_dir() and not any(path.iterdir()):
                path.rmdir()
        with ZipFile(archive) as z:
            for name in expected["changed"]:
                dest = staged/name
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(z.read("files/"+name))
        if snapshot(staged) != new_map:
            raise ValueError("Staged content does not match independently reviewed target")
        active.rename(backup)
        try:
            staged.rename(active)
            if fail_health:
                raise RuntimeError("Simulated health check failure")
            if snapshot(active) != new_map:
                raise ValueError("Swapped tree verification failed")
        except Exception:
            if active.exists():
                shutil.rmtree(active)
            backup.rename(active)
            if snapshot(active) != old_map:
                raise RuntimeError("Rollback verification failed")
            if not fail_health:
                raise
            return {"result":"rolled_back","files":len(old_map)}
        if snapshot(backup) != old_map:
            raise ValueError("Backup verification failed")
        return {"result":"staged_and_swapped","changed":len(expected["changed"]),
                "removed":len(expected["removed"]),"files":len(new_map)}
