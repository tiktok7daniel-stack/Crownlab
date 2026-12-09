from dataclasses import replace
import socket
import threading
import time
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest

from clashai import analysis, device
from clashai.brain import Decision
from clashai.hand import HandRecognizer, SlotReading


def test_read_only_device_does_not_open_a_control_socket(monkeypatch, tmp_path):
    server = tmp_path / "scrcpy-server"
    server.touch()
    monkeypatch.setattr(device, "SERVER_LOCAL", str(server))
    adb = Mock()
    monkeypatch.setattr(device, "_adb", adb)
    process = Mock()
    process.poll.return_value = None
    launch = Mock(return_value=process)
    monkeypatch.setattr(device.subprocess, "Popen", launch)

    client, peer = socket.socketpair()
    with client, peer:
        connection = Mock(return_value=client)
        monkeypatch.setattr(device.Device, "_connect", connection)
        monkeypatch.setattr(device.Device, "wait_frame", lambda *args, **kwargs: True)
        monkeypatch.setattr(device.threading, "Thread", Mock())
        with device.Device("test-usb", control=False) as dev:
            assert "control=false" in launch.call_args.args[0]
            assert "send_stream_meta=false" in launch.call_args.args[0]
            assert "stay_awake=false" in launch.call_args.args[0]
            connection.assert_called_once_with(expect_dummy=True)
            assert dev._control is None
            with pytest.raises(RuntimeError, match="input is unavailable"):
                dev.tap(20, 20)
        assert not dev.alive
        assert adb.call_args.args[1:3] == ("forward", "--remove")


def test_device_wait_fails_after_disconnect_even_with_old_frame():
    dev = device.Device("test-usb", control=False)
    dev._frame = np.zeros((10, 10, 3), dtype=np.uint8)
    dev.frame_count = 2
    assert not dev.wait_frame(timeout=0, after=1)


def test_startup_waits_until_the_first_frame_is_actually_decoded(monkeypatch):
    dev = device.Device("test-usb", control=False)
    dev._running = True
    ready_to_decode = threading.Event()
    check_initial_state = dev._new_frame.wait_for

    def wait_for(predicate, timeout):
        assert not predicate(), "frame counter zero does not represent a decoded frame"
        ready_to_decode.set()
        return check_initial_state(predicate, timeout)

    def decode_first_frame():
        if ready_to_decode.wait(1):
            with dev._new_frame:
                dev._frame = np.zeros((10, 10, 3), dtype=np.uint8)
                dev.frame_count = 1
                dev._new_frame.notify_all()

    monkeypatch.setattr(dev._new_frame, "wait_for", wait_for)
    worker = threading.Thread(target=decode_first_frame)
    worker.start()
    try:
        assert dev.wait_frame(timeout=1)
    finally:
        worker.join(timeout=2)


def test_failed_capture_start_removes_forward(monkeypatch, tmp_path):
    server = tmp_path / "scrcpy-server"
    server.touch()
    monkeypatch.setattr(device, "SERVER_LOCAL", str(server))
    adb = Mock()
    monkeypatch.setattr(device, "_adb", adb)
    launch = Mock(side_effect=OSError("could not start"))
    monkeypatch.setattr(device.subprocess, "Popen", launch)
    with pytest.raises(OSError, match="could not start"):
        device.Device("test-usb", control=False).start()
    assert adb.call_args.args[1:3] == ("forward", "--remove")


def test_duplicate_recognition_is_rejected_at_each_slot(monkeypatch):
    example = SlotReading((0, 0, 1, 1), [("cannon", 0.9), ("knight", 0.5)],
                          0.4, 0.55, 0.08, "cannon", "recognized", True)
    variants = [example, replace(example), replace(example, card="knight"), replace(example, card=None)]
    recognizer = HandRecognizer()
    monkeypatch.setattr(recognizer, "_read_slot", lambda _, slot: variants[slot])
    slots = recognizer.read(np.zeros((1, 1, 3), dtype=np.uint8))
    assert [slot.card for slot in slots] == [None, None, "knight", None]
    assert [slot.status for slot in slots[:2]] == ["duplicate", "duplicate"]


def test_ambiguous_distinct_labels_abstain(monkeypatch):
    recognizer = HandRecognizer(
        [("rocket", np.array([0.89, 0.0])), ("rocket", np.array([0.85, 0.0])),
         ("the-log", np.array([0.84, 0.0]))], threshold=0.62, margin=0.08
    )
    monkeypatch.setattr("clashai.hand._feat", lambda _: np.array([1.0, 0.0]))
    result = recognizer._read_slot(np.zeros((1280, 578, 3), dtype=np.uint8), 0)
    assert result.card is None and result.status == "ambiguous"
    assert [name for name, _ in result.candidates] == ["rocket", "the-log"]
    assert result.margin == pytest.approx(0.05)


def test_analysis_keeps_unsupported_cards_out_of_brain_and_records_rejection(monkeypatch):
    monkeypatch.setattr(analysis.battle, "in_battle", lambda _: True)
    monkeypatch.setattr(analysis.battle, "read_elixir", lambda _: 10)
    slots = [SlotReading((0, 0, 2, 2), [], 0.0, 0.62, 0.08, card, "recognized", True)
             for card in ("rocket", "valkyrie", "witch", "wizard")]
    recognizer = SimpleNamespace(read=lambda _: slots)
    detector = Mock(return_value=[])
    detector.trails = {}
    brain = SimpleNamespace(last_seen=[], decide=Mock(return_value=Decision("rocket", 0, 0.5, 0.6, "test")))
    analyzer = analysis.Analysis(recognizer, detector, brain)
    row = analyzer.process(np.zeros((1280, 578, 3), dtype=np.uint8), 3, 0.5)
    assert row["tactical_hand"] == [None, None, "witch", None]
    assert row["playable"] == {"witch": 2}
    assert row["decision"]["card"] == "rocket"
    assert row["outcome"] == "proposal_rejected"
    assert row["wait_reason"] == "proposal_card_not_playable"
    assert brain.decide.call_count == 1


def test_stale_frame_does_not_reach_recognition_or_brain():
    recognizer, detector, brain = Mock(), Mock(), Mock()
    analyzer = analysis.Analysis(recognizer, detector, brain)
    img = np.zeros((1280, 578, 3), dtype=np.uint8)
    row = analyzer.process(img, 1, 0.0, time.perf_counter() - analysis.STALE_SECONDS - 0.1)
    assert row["outcome"] == "stale_frame" and row["decision"] is None
    detector.assert_not_called()
    recognizer.read.assert_not_called()
    brain.decide.assert_not_called()


def test_nonbattle_frame_does_not_yield_tactics():
    recognizer, detector, brain = Mock(), Mock(), Mock()
    analyzer = analysis.Analysis(recognizer, detector, brain)
    row = analyzer.process(np.zeros((1280, 578, 3), dtype=np.uint8), 1, 0.0)
    assert row["outcome"] == "outside_battle"
    detector.assert_not_called()
    brain.decide.assert_not_called()
