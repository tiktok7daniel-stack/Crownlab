from types import SimpleNamespace

import numpy as np
import pytest

from clashai.hand import SlotReading
from clashai.neural import NeuralAnalysis, ReviewedTelemetry
from clashai.neural_telemetry import ObservedCountdown, _verified_bar_elixir, visible_opening_banner


def test_clock_recovers_from_a_bad_first_read_without_prediction():
    clock = ObservedCountdown()
    assert not clock.observe(153, 0)
    assert not clock.observe(175, 0.25)
    assert clock.observe(174, 0.5)
    assert clock.anchor == (174, 0.5)


def test_clock_rejects_rewinds_and_requires_new_consecutive_evidence():
    clock = ObservedCountdown()
    assert not clock.observe(180, 0)
    assert clock.observe(180, 0.25)
    assert not clock.observe(179, 0.25)
    assert not clock.observe(166, 2)
    assert not clock.observe(166, 2.25)
    assert not clock.observe(178, 2.5)
    assert clock.observe(177, 2.75)


def test_clock_withholds_conflicting_readers_until_visible_history_resolves_them():
    clock = ObservedCountdown()
    assert clock.choose([175, 153], 0) is None
    assert clock.choose([175, 175], 0) == 175
    assert not clock.observe(175, 0)
    assert clock.observe(175, 0.25)
    assert clock.choose([174, 153], 0.5) == 174
    assert clock.choose([174, 175], 0.5) is None
    assert clock.choose([154], 0.75) is None


def test_automatic_rejects_duplicate_frames_and_clears_session_memory():
    resets = []
    policy = SimpleNamespace(reset=lambda: resets.append("policy"))
    telemetry = SimpleNamespace(reset=lambda: resets.append("telemetry"))
    analysis = NeuralAnalysis(policy, ReviewedTelemetry(), None, telemetry)
    image = np.zeros((2, 2, 3), dtype=np.uint8)
    changed = np.ones_like(image)
    assert not analysis.duplicate(image, 10, 1)
    assert analysis.duplicate(image, 11, 1.25)
    assert analysis.duplicate(changed, 9, 1.5)
    assert analysis.duplicate(changed, 12, 0.75)
    assert not analysis.duplicate(changed, 12, 1.5)
    analysis.last_decision = ("WAIT", None, None)
    analysis.reset()
    assert resets == ["policy", "telemetry"]
    assert analysis.last_decision is None
    assert not analysis.duplicate(image, 1, 0)


def test_opening_banner_requires_exact_observed_text(monkeypatch):
    screen = np.zeros((240, 108, 3), dtype=np.uint8)
    outputs = iter((b"FIGHT!\n", b"FIGHT\n", b"FIGHT! continued\n"))
    monkeypatch.setattr("clashai.neural_telemetry.subprocess.run",
                        lambda *args, **kwargs: SimpleNamespace(stdout=next(outputs)))
    assert visible_opening_banner(screen, "ocr")
    assert not visible_opening_banner(screen, "ocr")
    assert not visible_opening_banner(screen, "ocr")


def test_tower_bar_crop_uses_only_an_unambiguous_team_and_site():
    from clashai.neural_telemetry import AutomaticTelemetry

    frame = np.ones((2400, 1080, 3), dtype=np.uint8)
    bar = dict(class_name="tower-bar", team="ally", confidence=.9, center_x=222, center_y=1384,
               x1=129, x2=315, y1=1359, y2=1410)
    roi = (170, 1443, 120, 35)
    extract = AutomaticTelemetry._tower_bar_crop
    assert extract(frame, [bar], "own_support_left", roi).shape == (41, 93, 3)
    assert extract(frame, [bar, bar], "own_support_left", roi) is None
    assert extract(frame, [dict(bar, team="enemy")], "own_support_left", roi) is None
    assert extract(frame, [dict(bar, center_x=860)], "own_support_left", roi) is None


def test_fixed_timer_requires_a_valid_visible_clock_string(monkeypatch):
    from clashai.neural_telemetry import _fixed_timer_text

    image = np.zeros((240, 108, 3), dtype=np.uint8)
    outputs = iter(("1:57", "2:72", "", "37", "", "1:57  ", ""))
    monkeypatch.setattr("clashai.neural_telemetry._ocr_white_text", lambda *args: next(outputs))
    assert _fixed_timer_text(image, "ocr") == "1:57"
    assert _fixed_timer_text(image, "ocr") is None
    assert _fixed_timer_text(image, "ocr") is None
    assert _fixed_timer_text(image, "ocr") is None


def test_meter_fallback_requires_consistent_visible_fill():
    img = np.zeros((2400, 1080, 3), dtype=np.uint8)
    img[2342:2364, 308:1031] = (120, 35, 40)
    img[2342:2364, 308:597] = (225, 58, 210)
    assert _verified_bar_elixir(img, 4)
    assert not _verified_bar_elixir(img, 6)
    img[2342:2364, 850:1031] = (225, 58, 210)
    assert not _verified_bar_elixir(img, 6.5)


@pytest.mark.parametrize("shadow", [False, True])
def test_neural_placement_prepares_existing_executor_coordinates_only(monkeypatch, shadow):
    cards = ["skeletons", "ice-spirit", "fireball", "ice-golem"]
    slots = [SlotReading((0, 0, 1, 1), [], 0, 0, 0, name, "recognized", True) for name in cards]
    telemetry = SimpleNamespace(shadow=shadow, read=lambda *args: ({"time_left": 150}, object()))
    policy = SimpleNamespace(previous_time=None, interval=.25,
                             decide=lambda _: (("PLAY", 1, (14, 23)), 10.0))
    recognizer = SimpleNamespace(next_card_state=lambda _: ("cannon", False))
    observation = SimpleNamespace(legal_play=np.ones((4, 32, 18), dtype=bool))
    monkeypatch.setattr("clashai.neural.visual_observation", lambda *args, **kwargs: (observation, 6.0))
    analysis = NeuralAnalysis(policy, None, recognizer, telemetry)
    row = {}
    analysis.analyze(np.zeros((2400, 1080, 3), dtype=np.uint8), 3, 5, slots, 8, [], row)
    if shadow:
        assert row["outcome"] == "diagnostic_play"
        assert row["decision"] is None
        assert "execution_preview" not in row
    else:
        assert row["outcome"] == "proposal"
        assert row["execution_preview"] == {"status": "control_disabled", "frame": 3, "slot": 1,
                                             "target": (858, 1332)}
