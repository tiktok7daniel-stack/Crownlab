from types import SimpleNamespace
import hashlib
import json

import numpy as np
import pytest

from clashai.neural import DECK, HogRecognition, NeuralAnalysis, ReviewedTelemetry, validate_selection, visual_observation


def test_engine_selection_requires_explicit_deck_compatibility():
    validate_selection("native", "native")
    validate_selection("native", "phone")
    validate_selection("cr-bot", "hog26")
    with pytest.raises(RuntimeError, match="base-form Hog"):
        validate_selection("cr-bot", "native")
    with pytest.raises(RuntimeError, match="Hog 2.6"):
        validate_selection("native", "hog26")


def test_reviewed_evidence_is_pinned_to_original_video_and_deck(tmp_path):
    source = tmp_path / "source.mp4"
    source.write_bytes(b"fixture")
    sidecar = tmp_path / "sidecar.json"
    sidecar.write_text(json.dumps({
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "base_deck": sorted(DECK), "frames": {"20": {"time_left": 17}},
    }))
    assert ReviewedTelemetry(sidecar, source).frames["20"]["time_left"] == 17
    source.write_bytes(b"other media")
    with pytest.raises(RuntimeError, match="video SHA-256"):
        ReviewedTelemetry(sidecar, source)


@pytest.mark.parametrize("unsupported", ["evo-skeletons", "skeleton-army", "musketeer-hero", None])
def test_unrepresented_cards_fail_before_loading_observations(unsupported):
    with pytest.raises(ValueError, match="supported base-form"):
        visual_observation([unsupported, "ice-golem", "fireball", "log"], [True] * 4, 9.0,
                           [], (1280, 578, 3), {})


def test_missing_active_king_health_is_not_filled():
    cards = ["skeletons", "ice-golem", "fireball", "log"]
    ready = [True] * 4
    with pytest.raises(ValueError, match="active King HP"):
        visual_observation(cards, ready, 9.0, [], (1280, 578, 3), dict(
            hand=cards, ready=ready, elixir_display=9, next_card="cannon", time_left=90, phase="regulation",
            tower_hp=[3000, None, 3000, 3000, None, 3000], king_active=[True, False],
            enemy_history_reviewed=True,
        ))


def test_hud_does_not_normalize_a_hero_or_evolution_to_a_base_form():
    recognizer = object.__new__(HogRecognition)
    recognizer.hud = SimpleNamespace(_is_evolved_slot=lambda tile: (tile, False))
    assert recognizer._unsupported_form("musketeer-hero", False)
    assert recognizer._unsupported_form("cannon-ev1", False)
    assert recognizer._unsupported_form("skeletons", True)
    assert not recognizer._unsupported_form("skeletons", False)


def test_unreviewed_frame_never_reaches_neural_inference():
    fail = lambda *args: pytest.fail("Inference must not run without telemetry")
    analyzer = NeuralAnalysis(SimpleNamespace(decide=fail), ReviewedTelemetry(), SimpleNamespace(next_card=fail))
    row = {}
    analyzer.analyze(np.zeros((1, 1, 3), dtype=np.uint8), 3, 0.1, [], 0.0, [], row)
    assert row["observation"] == "rejected"
    assert row["decision"] is None
    assert row["inference_ms"] is None
    assert "Missing reviewed" in row["wait_reason"]
