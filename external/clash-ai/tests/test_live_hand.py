import numpy as np
import pytest

from clashai import battle
from clashai.hand import card_crop_box, card_readiness


@pytest.mark.parametrize("height,width", [(1280, 578), (1920, 867), (2688, 1216)])
def test_proportional_crop_preserves_phone_padding(height, width):
    img = np.zeros((height, width, 3), dtype=np.uint8)
    x0, y0, x1, y1 = battle.card_box(img, 2)
    left, top, right, bottom = card_crop_box(img, 2, proportional=True)
    assert (left - x0) / (x1 - x0) == pytest.approx(5 / 92, abs=0.006)
    assert (top - y0) / (y1 - y0) == pytest.approx(5 / 115, abs=0.005)
    assert right == x1 - (left - x0) and bottom == y1 - (top - y0)


def test_card_cost_badge_ignores_blue_empty_slot_and_grey_card_art():
    img = np.zeros((1280, 578, 3), dtype=np.uint8)
    x0, y0, x1, y1 = battle.card_box(img, 2)
    patch = img[y0:y1, x0:x1]
    patch[:, :patch.shape[1] // 2] = (230, 80, 10)
    patch[:, patch.shape[1] // 2:] = (130, 130, 130)
    assert not card_readiness(img, 2)
    h, w = patch.shape[:2]
    patch[int(.80*h):, int(.38*w):int(.62*w)] = (190, 25, 210)
    assert card_readiness(img, 2)
