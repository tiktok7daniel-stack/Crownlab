"""Archive just the committed application tree, never its enclosing repository."""
import subprocess
from pathlib import Path


def _git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], check=True,
                          capture_output=True, text=True).stdout.rstrip("\r\n")


def archive_application(root: Path, destination: Path) -> None:
    root = root.resolve()
    destination = destination.resolve()
    top = Path(_git(root, "rev-parse", "--show-toplevel"))
    prefix = _git(root, "rev-parse", "--show-prefix")
    tree = "HEAD:" + prefix.rstrip("/") if prefix else "HEAD"
    # Run from the repository root: git archive applies the working-directory
    # prefix to its path selection even if a nested tree object is supplied.
    _git(top, "archive", "--format=tar", "-o", str(destination), tree)
