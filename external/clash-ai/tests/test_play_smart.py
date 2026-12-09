"""Regression coverage for the recorded-video entry point."""

import runpy
import sys
import types
from pathlib import Path

import av
import numpy as np
import pytest

from clashai import battle


def test_dry_replay_decodes_every_frame_below_four_fps(tmp_path, monkeypatch):
    replay = tmp_path / "one-fps.mp4"
    with av.open(str(replay), "w") as video:
        stream = video.add_stream("mpeg4", rate=1)
        stream.width = stream.height = 32
        stream.pix_fmt = "yuv420p"
        frame = np.zeros((32, 32, 3), dtype=np.uint8)
        for _ in range(2):
            video.mux(stream.encode(av.VideoFrame.from_ndarray(frame, format="bgr24")))
        video.mux(stream.encode())

    with av.open(str(replay)) as video:
        assert video.streams.video[0].average_rate == 1

    detector_module = types.ModuleType("clashai.detect")
    detector_module.Detector = lambda *, track: None
    detector_module.draw = None
    monkeypatch.setitem(sys.modules, "clashai.detect", detector_module)
    frames = []

    def reject_frame(image):
        frames.append(image.shape)
        return False

    monkeypatch.setattr(battle, "in_battle", reject_frame)
    script = Path(__file__).resolve().parents[1] / "scripts" / "play_smart.py"
    monkeypatch.setattr(
        sys, "argv", [str(script), "--dry", str(replay), "--out", str(tmp_path / "out")]
    )
    runpy.run_path(str(script), run_name="__main__")

    assert frames == [(32, 32, 3), (32, 32, 3)]


def test_dry_replay_passes_presentation_time_to_detector_and_brain(tmp_path, monkeypatch):
    replay = tmp_path / "variable-pts.mp4"
    with av.open(str(replay), "w") as video:
        stream = video.add_stream("mpeg4", rate=1)
        stream.width = stream.height = 32
        stream.pix_fmt = "yuv420p"
        image = np.zeros((32, 32, 3), dtype=np.uint8)
        for pts in (0, 1, 3):
            frame = av.VideoFrame.from_ndarray(image, format="bgr24")
            frame.pts = pts
            video.mux(stream.encode(frame))
        video.mux(stream.encode())

    detector_times, brain_times = [], []

    class Detector:
        trails = {}

        def __init__(self, *, track):
            pass

        def __call__(self, frame, *, t):
            detector_times.append(t)
            return []

    class Brain:
        to_seen = staticmethod(lambda *args: [])

        def decide(self, seen, hand, ready, elixir, now):
            brain_times.append(now)
            return None

    detector_module = types.ModuleType("clashai.detect")
    detector_module.Detector = Detector
    detector_module.draw = None
    monkeypatch.setitem(sys.modules, "clashai.detect", detector_module)
    monkeypatch.setattr("clashai.brain.Brain", Brain)
    monkeypatch.setattr("clashai.hand.read_hand", lambda *args, **kwargs: [None] * 4)
    monkeypatch.setattr(battle, "in_battle", lambda _: True)
    monkeypatch.setattr(battle, "card_ready", lambda *args: False)
    monkeypatch.setattr(battle, "read_elixir", lambda _: 0)
    script = Path(__file__).resolve().parents[1] / "scripts" / "play_smart.py"
    monkeypatch.setattr(sys, "argv", [str(script), "--dry", str(replay), "--out", str(tmp_path / "out")])
    runpy.run_path(str(script), run_name="__main__")

    assert detector_times == pytest.approx([0, 1, 3])
    assert brain_times == pytest.approx(detector_times)
