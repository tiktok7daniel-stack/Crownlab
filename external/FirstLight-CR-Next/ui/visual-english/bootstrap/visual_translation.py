"""Process-local translation overlay for the exact original FirstLight UI.
No original source file or artwork is modified. Only three named modules are intercepted.
"""
import hashlib
import importlib.abc
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import sys

def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

class VisualEnglishLoader(importlib.machinery.SourceFileLoader):
    def __init__(self, fullname, original, translation, entry):
        super().__init__(fullname, str(original))
        self.translation = translation
        self.entry = entry

    def _checked_bytes(self):
        if _sha(Path(self.path)) != self.entry["original_sha256"]:
            raise ImportError("Original visual UI changed: " + self.path)
        data = self.translation.read_bytes()
        if hashlib.sha256(data).hexdigest() != self.entry["translated_sha256"]:
            raise ImportError("Translated visual UI hash mismatch: " + str(self.translation))
        return data

    def get_code(self, fullname):
        # Keep the original module filename and package identity so all original
        # assets, relative imports, and source-relative resources still resolve.
        return compile(self._checked_bytes(), self.path, "exec", dont_inherit=True)

    def get_source(self, fullname):
        return self._checked_bytes().decode("utf-8")

class VisualEnglishFinder(importlib.abc.MetaPathFinder):
    def __init__(self, original, stage):
        self.original = original.resolve()
        self.stage = stage.resolve()
        self.entries = json.loads((stage / "manifest.json").read_text(encoding="utf-8"))["modules"]

    def find_spec(self, fullname, path=None, target=None):
        entry = self.entries.get(fullname)
        if entry is None:
            return None
        original = self.original / entry["path"]
        spec = importlib.machinery.PathFinder.find_spec(fullname, path, target)
        if spec is None or not spec.origin or Path(spec.origin).resolve() != original.resolve():
            raise ImportError("Unexpected original visual UI source for " + fullname)
        translation = self.stage / "translated" / entry["path"]
        return importlib.util.spec_from_file_location(
            fullname, original, loader=VisualEnglishLoader(fullname, original, translation, entry)
        )

def install():
    source = os.environ.get("FIRSTLIGHT_VISUAL_ORIGINAL")
    stage = os.environ.get("FIRSTLIGHT_VISUAL_STAGE")
    if not source or not stage:
        return
    if not any(isinstance(f, VisualEnglishFinder) for f in sys.meta_path):
        sys.meta_path.insert(0, VisualEnglishFinder(Path(source), Path(stage)))
