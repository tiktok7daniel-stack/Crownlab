"""Clean configuration for staged Crownlab distribution packages."""
import re
from pathlib import Path


def write_distribution_config(app: Path) -> None:
    """Use only the committed template; never read the developer's local config."""
    src = app / "src"
    target = src / "configs.py"
    if target.exists() or target.is_symlink():
        raise ValueError("Distribution archive already contains configs.py; audit it before packaging")
    template = (src / "configs.template.py").read_text(encoding="utf-8")
    clean, count = re.subn(r"(?m)^AUTO_START_EMULATOR[ \t]*=.*$", "AUTO_START_EMULATOR = False", template)
    if count != 1:
        raise ValueError("Expected exactly one AUTO_START_EMULATOR setting in the template")
    compile(clean, str(target), "exec")
    with target.open("x", encoding="utf-8") as f:
        f.write(clean)
