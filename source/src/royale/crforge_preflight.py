"""Read-only local simulator inventory; never installs or launches anything."""
import json
import re
from pathlib import Path

TABLES = ("spells_characters", "spells_buildings", "spells_other")


def locked_tables(engine, cache):
    """Select the exact pinned table directory, never the newest arbitrary cache."""
    try:
        version = next((line[8:].strip() for line in (engine / "crforge-data.lock").read_text(
            encoding="utf-8").splitlines() if line.startswith("version=")), "")
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", version):
            return None
        folder = cache / "tables" / version
        return folder if (folder / "build.properties").is_file() else None
    except (OSError, UnicodeError):
        return None


def inventory(engine, python, cache, java=None, javac=None):
    """Static prerequisites only. A successful inventory is not an engine test."""
    engine, python, cache = map(Path, (engine, python, cache))
    rows = []

    def add(key, label, path, ok, reason):
        rows.append(dict(key=key, label=label, path=str(path) if path else None,
                         present=bool(ok), detail="Found (not executed)" if ok else reason))

    def jars(path):
        try:
            return any(f.is_file() and f.stat().st_size > 0 for f in path.glob("*.jar"))
        except OSError:
            return False

    lock = engine / "crforge-data.lock"
    add("source", "CRForge checkout", engine, engine.is_dir() and lock.is_file(),
        "Locate the authorized CRForge checkout with its data lock.")
    add("python", "Isolated Python", python, python.is_file(),
        "Configure the dedicated Python environment.")
    headless = engine / "env/build/install/env/lib"
    add("headless", "Headless engine JARs", headless, jars(headless),
        "The local engine distribution is missing.")
    desktop = engine / "desktop/build/install/desktop/lib"
    add("desktop", "Native visualizer JARs", desktop, jars(desktop),
        "The local desktop distribution is missing.")
    folder = locked_tables(engine, cache)
    add("tables", "Pinned simulator data", folder or cache / "tables", folder is not None,
        "No readable table directory matching crforge-data.lock.")
    for name in TABLES:
        path = folder / (name + ".json") if folder else None
        valid = False
        if path:
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                valid = isinstance(data, dict) and type(data.get("id")) is int and isinstance(
                    data.get("rows"), dict) and bool(data["rows"])
            except (OSError, ValueError, UnicodeError):
                pass
        add(name, name.replace("_", " ").title(), path, valid,
            "Missing or malformed card table for the pinned data version.")
    add("java", "Java runtime", java, bool(java and Path(java).is_file()),
        "Java executable not found.")
    add("javac", "Java compiler", javac, bool(javac and Path(javac).is_file()),
        "A JDK is required for the model-enabled visualizer.")
    source = engine / "desktop/src/main/java/org/crforge/desktop"
    patch_sources = (source / "screen/DebugGameScreen.java", source / "battle/BattleSession.java")
    add("visualizer_source", "Visualizer source files", source, all(p.is_file() for p in patch_sources),
        "Source files required by the existing local visualizer adapter are missing.")
    found = {r["key"] for r in rows if r["present"]}
    shared = {"source", "tables", "java", *TABLES}
    headless_keys = shared | {"python", "headless"}
    visualizer_keys = shared | {"desktop"}
    return dict(checks=rows, data_version=folder.name if folder else None,
                headless_files_ready=headless_keys <= found,
                visualizer_files_ready=visualizer_keys <= found,
                model_visualizer_files_ready=(headless_keys | visualizer_keys | {"javac", "visualizer_source"}) <= found,
                runtime_verified=False)
