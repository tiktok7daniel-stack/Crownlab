import os
import json
import zipfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
source = Path(r"C:\AI\CR-Vision")
models = root / "models" / "vision"

print("=== SPECIALIZED MODELS ===")

names = [
    "hand_classifier_best.pt",
    "next_classifier_best.pt",
    "tower_hp_crnn_best.pt",
    "audio_card_classifier_best.pt"
]

inventory = []

for name in names:
    path = models / name

    entry = {
        "name": name,
        "exists": path.is_file()
    }

    if path.is_file():
        entry["bytes"] = path.stat().st_size
        entry["zip_checkpoint"] = zipfile.is_zipfile(path)

        if entry["zip_checkpoint"]:
            with zipfile.ZipFile(path) as z:
                entry["archive_entries"] = z.namelist()[:12]

    inventory.append(entry)
    print(json.dumps(entry, indent=2))

print("\n=== SOURCE IMPLEMENTATIONS ===")

keywords = [
    "classifier", "crnn", "elixir",
    "tower_hp", "card_names", "card_classes",
    "hand_classifier", "next_classifier",
    "class_names", "class_to_idx",
    "ocr", "preprocess"
]

matches = []

for folder, dirs, files in os.walk(source):
    dirs[:] = [
        d for d in dirs
        if d.lower() not in {
            ".git", ".venv", "venv", "__pycache__",
            "node_modules", ".pytest_cache"
        }
    ]

    for name in files:
        path = Path(folder) / name

        if path.suffix.lower() not in {
            ".py", ".json", ".yaml", ".yml", ".toml"
        }:
            continue

        if path.stat().st_size > 512000:
            continue

        try:
            content = path.read_text(
                encoding="utf-8-sig",
                errors="replace"
            )
        except OSError:
            continue

        lines = [
            {"line": i, "text": line.strip()[:300]}
            for i, line in enumerate(
                content.splitlines(), 1
            )
            if any(k in line.lower() for k in keywords)
        ]

        if lines:
            item = {
                "file": str(path.relative_to(source)),
                "matches": lines[:40]
            }

            matches.append(item)
            print(item["file"], "| matches:", len(lines))

report = {
    "models": inventory,
    "source_files": matches,
    "model_load_verified": False
}

output = root / "reports" / "vision-v3-inventory.json"

output.write_text(
    json.dumps(report, indent=2),
    encoding="utf-8"
)

print("\n=== VISION V3 INVENTORY COMPLETE ===")
print("Source files:", len(matches))
print("Report:", output)
