"""Verify calibrated report units and orientation without interpreting scans."""

import numpy as np
import pytest

from reports.overview import distance, metrics, tooth_label
from utils.geometry import describe


def test_orientation_and_projection():
    r = {}
    assert tooth_label(r, "image left") == "Wisdom tooth"
    assert distance(r, None) == "Outline needed"
    assert distance(r, {"distance_px": None}) == "Trace needed"
    r.update(orientation="right", mm_per_px=0.2)
    assert tooth_label(r, "image left") == "Tooth 48"
    assert tooth_label(r, "image right") == "Tooth 38"
    assert distance(r, {"distance_px": 12}) == "2.40 mm"
    assert "Overlap" in distance(r, {"distance_px": 0})
    r["orientation"] = "left"
    assert tooth_label(r, "image left") == "Tooth 38"


def test_scale_and_missing_side():
    mask = np.zeros((32, 128), np.uint8)
    mask[10:14, 6:49] = 255
    result, mask, _ = describe(mask, [])
    rows = metrics(result, mask)
    result["mm_per_px"] = 0.2
    converted, missing = metrics(result, mask)
    assert missing["length"] is None and missing["area"] is None
    assert converted["area"] == pytest.approx(rows[0]["area"] * 0.04)
    for k in ["length", "min_width", "max_width", "mean_width", "perimeter"]:
        assert converted[k] == pytest.approx(rows[0][k] * 0.2)
    assert converted["tortuosity"] == rows[0]["tortuosity"]
    assert converted["curvature"] == pytest.approx(rows[0]["curvature"] * 5)
