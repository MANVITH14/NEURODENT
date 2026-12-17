"""Geometric invariants, independent of model accuracy."""

import numpy as np
import pytest

from utils.wisdom import projected_gap


def test_distance_and_laterality():
    mask = np.zeros((24, 55), np.uint8)
    mask[9:12, 40:43] = 255
    mask[6, 26] = 255
    right = [[28, 1], [36, 1], [36, 6], [28, 6]]
    gap = projected_gap(mask, right)
    assert gap["side"] == "image right"
    assert gap["distance_px"] == 5
    assert gap["segment"] == [[36, 6], [40, 9]]
    mask[:, 27:] = 0
    assert projected_gap(mask, right)["distance_px"] is None


def test_overlap_and_invalid_polygons():
    mask = np.zeros((24, 55), np.uint8)
    mask[8:11, 9:12] = 255
    for points in [
        [[1, 1], [15, 1], [15, 15], [1, 15]],
        [[4, 2], [10, 3], [10, 9], [4, 9]],
    ]:
        gap = projected_gap(mask, points)
        assert gap["distance_px"] == 0 and gap["status"] == "overlap"
    for points in [
        [[1, 1], [5, 5], [1, 5], [5, 1]],
        [[1, 1], [44, 1], [3, 4]],
        [[1, 1], [-1, 1], [3, 4]],
    ]:
        with pytest.raises(ValueError):
            projected_gap(mask, points)
