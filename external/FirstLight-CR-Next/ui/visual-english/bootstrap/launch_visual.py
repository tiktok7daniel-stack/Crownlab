"""Launch the original UI with the verified translation overlay."""
import os
from pathlib import Path
import runpy
import sys
from visual_translation import install, VisualEnglishLoader
import importlib.util

root = Path(os.environ["FIRSTLIGHT_VISUAL_ORIGINAL"]).resolve()
os.chdir(root)
sys.path.insert(0, str(root))
install()
for name in ("native_runner.user_interface", "native_runner.visual_deck", "native_runner.native_overlay"):
    spec = importlib.util.find_spec(name)
    if spec is None or not isinstance(spec.loader, VisualEnglishLoader):
        raise RuntimeError("Translation overlay not active: " + name)
    spec.loader.get_code(name)
if sys.argv[1:] == ["--translation-check"]:
    print("VISUAL ENGLISH OVERLAY VERIFIED")
else:
    runpy.run_module("native_runner.user_interface", run_name="__main__", alter_sys=True)
