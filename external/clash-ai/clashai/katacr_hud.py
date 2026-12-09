"""Optional KataCR HUD detection in its own pinned Ultralytics environment."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import file_digest
import json
import os
from pathlib import Path
import struct
import subprocess
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
MODEL_DIR = ROOT / "third_party/cr-bot/assets/models"
REVISION = "36ceb9fcfbd117c2ce3d97eacee435c1898eb7b8"
WEIGHTS = {
    "detector1_v0.7.13.pt": "72707f7af25a6b95e9dc8c3dbbf317cc727dbc5d7b457dae64b5c32e9a7024f2",
    "detector2_v0.7.13.pt": "613062634618679418ef238acb6077c7357dfafde32b4f6078dde346f73d865a",
}
CLASSES = {"bar", "clock", "tower-bar", "king-tower-bar", "goblin-barrel"}
HEADER = struct.Struct("<III")


def overlap(a, b):
    width = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    height = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    area = width * height
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - area
    return area / union if union > 0 else 0


def merge(rows):
    """Collapse overlapping detections, abstaining when their team labels conflict."""
    kept = []
    remaining = sorted(rows, key=lambda row: row[2], reverse=True)
    while remaining:
        best, *remaining = remaining
        duplicates = [row for row in remaining
                      if row[0] == best[0] and overlap(row[3], best[3]) >= 0.5]
        remaining = [row for row in remaining if row not in duplicates]
        if all(row[1] == best[1] for row in duplicates):
            kept.append(best)
        elif best[0] == "clock":
            kept.append(("clock-unknown", best[1], best[2], best[3]))
    return kept


class KataHud:
    def __init__(self, runtime, device="cuda:0"):
        python, source, overlay = map(str, runtime)
        self.command = [python, "-B", str(Path(__file__).resolve()), source, overlay, device]

    def __enter__(self):
        self.process = subprocess.Popen(
            self.command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        self.io = ThreadPoolExecutor(max_workers=1)
        try:
            if self.io.submit(self._receive).result(timeout=120) != "ready":
                raise RuntimeError("Unexpected KataCR HUD startup response")
        except BaseException:
            self.__exit__()
            raise
        return self

    def __exit__(self, *_):
        if self.process.poll() is None:
            self.process.kill()
        self.process.wait()
        self.io.shutdown(wait=True)
        self.process.stdin.close()
        self.process.stdout.close()

    def _receive(self):
        message = self.process.stdout.readline(65536)
        if not message.endswith(b"\n"):
            raise RuntimeError("KataCR HUD worker stopped or returned an invalid response")
        return json.loads(message)

    def _exchange(self, sequence, image):
        height, width = image.shape[:2]
        self.process.stdin.write(HEADER.pack(sequence, height, width))
        self.process.stdin.write(memoryview(np.ascontiguousarray(image)).cast("B"))
        self.process.stdin.flush()
        return self._receive()

    def __call__(self, image, sequence):
        from clashai.detect_yolo import Unit

        try:
            frame, rows = self.io.submit(self._exchange, sequence, image).result(timeout=15)
        except TimeoutError as exc:
            self.process.kill()
            raise RuntimeError("KataCR HUD response timed out") from exc
        if frame != sequence:
            raise RuntimeError("KataCR HUD response belongs to a different frame")
        return [Unit(-1, name, bool(side), conf, tuple(box)) for name, side, conf, box in rows]


def _load(source, overlay):
    git = ["git", "-c", f"safe.directory={source}", "--no-optional-locks", "-C", source]
    if (subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip() != REVISION or
            subprocess.check_output([*git, "status", "--porcelain", "--untracked-files=no"], text=True).strip()):
        raise RuntimeError("Expected the clean pinned KataCR checkout")
    for filename, digest in WEIGHTS.items():
        with (MODEL_DIR / filename).open("rb") as file:
            if file_digest(file, "sha256").hexdigest() != digest:
                raise RuntimeError(f"KataCR HUD weight hash mismatch for {filename}")

    os.environ["TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD"] = "1"
    sys.path[:0] = [overlay, source]

    import ultralytics
    from ultralytics.engine.model import Model
    from katacr.yolov8.custom_model import CRDetectionModel
    from katacr.yolov8.custom_predict import CRDetectionPredictor

    if ultralytics.__version__ != "8.1.24":
        raise RuntimeError("KataCR HUD requires Ultralytics 8.1.24")

    class HudModel(Model):
        @property
        def task_map(self):
            return {"detect": {"model": CRDetectionModel, "predictor": CRDetectionPredictor}}

    return [HudModel(str(MODEL_DIR / name), task="detect") for name in WEIGHTS]


def detect(image, models, device):
    height, width = image.shape[:2]
    x0, y0, x1, y1 = round(.02 * width), round(.07 * height), round(.98 * width), round(.77 * height)
    arena = image[y0:y1, x0:x1].copy()
    rows = []
    for model in models:
        result = model.predict(arena, device=device, conf=.5, verbose=False)[0]
        for x, y, right, bottom, conf, label, side in result.boxes.data.detach().cpu().tolist():
            name = result.names[int(label)]
            if name in CLASSES and side in (0, 1) and x < right and y < bottom:
                rows.append((name, int(side), conf, [
                    round(x) + x0, round(y) + y0, round(right) + x0, round(bottom) + y0,
                ]))
    return merge(rows)


def _worker(source, overlay, device):
    output = sys.stdout.buffer
    sys.stdout = sys.stderr
    models = _load(source, overlay)

    def reply(message):
        output.write((json.dumps(message, allow_nan=False) + "\n").encode())
        output.flush()

    reply("ready")
    while header := sys.stdin.buffer.read(HEADER.size):
        sequence, height, width = HEADER.unpack(header)
        if not (1 <= height <= 4096 and 1 <= width <= 4096):
            raise RuntimeError("Invalid HUD input image dimensions")
        data = sys.stdin.buffer.read(height * width * 3)
        image = np.frombuffer(data, np.uint8).reshape(height, width, 3)
        reply([sequence, detect(image, models, device)])


if __name__ == "__main__":
    _worker(*sys.argv[1:])
