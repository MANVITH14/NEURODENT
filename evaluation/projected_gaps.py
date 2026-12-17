"""Measure tooth-outline effects holding the estimated canal fixed.

This is not a validation of canal localization or anatomical clearance.
"""

import argparse
import json
from pathlib import Path

import cv2
import numpy as np

from models.localize import RegionPredictor
from models.molars import MolarPredictor
from utils.wisdom import projected_gap


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    cv2.setNumThreads(1)
    canal = RegionPredictor(Path("weights/region.onnx"))
    molars = MolarPredictor(Path("weights/molars.onnx"))
    gaps = []
    labeled = 0
    missed_canal = 0
    for path in sorted((args.folder / "img").glob("*.jpg")):
        if int(path.stem) % 10 != 1:
            continue
        annotation = json.loads(
            (args.folder / "ann" / (path.name + ".json")).read_text()
        )
        if not annotation["objects"]:
            continue
        im = cv2.imread(str(path), 0)
        truth = np.zeros_like(im)
        for obj in annotation["objects"]:
            if obj["classTitle"] in ("17", "32"):
                cv2.fillPoly(truth, [np.int32(obj["points"]["exterior"])], 1)
        mid = im.shape[1] // 2
        labeled += int(truth[:, :mid].any()) + int(truth[:, mid:].any())
        try:
            mask, _, _ = canal(im)
        except ValueError:
            missed_canal += 1
            continue
        for t in molars(im):
            left = t["side"] == "image left"
            expected = truth[:, :mid] if left else truth[:, mid:]
            if not expected.any():
                continue
            side_mask = mask[:, :mid] if left else mask[:, mid:]
            pred = projected_gap(mask, t["outline"])["distance_px"]
            if pred is None:
                continue
            reference = cv2.distanceTransform(
                (side_mask == 0).astype(np.uint8), cv2.DIST_L2, cv2.DIST_MASK_PRECISE
            )[expected > 0].min()
            gaps.append([pred, float(reference)])
    print(
        "Labeled tooth sides",
        labeled,
        "paired measurements",
        len(gaps),
        "scans without canal",
        missed_canal,
    )
    if gaps:
        predicted, reference = np.array(gaps).T
        print(
            "Mean absolute difference in pixels",
            round(float(np.abs(predicted - reference).mean()), 2),
        )
        print(
            "Median absolute difference in pixels",
            round(float(np.median(np.abs(predicted - reference))), 2),
        )
        print(
            "Overlap vs separation disagreements",
            int(((predicted == 0) != (reference == 0)).sum()),
        )


if __name__ == "__main__":
    main()
