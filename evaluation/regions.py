"""Evaluate only the annotated localization regions. Do not score width or centerline against boxes."""

import argparse
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
from models.localize import RegionPredictor


def evaluate(root: Path, model: Path):
    cv2.setNumThreads(1)
    predictor = RegionPredictor(model)
    seen = {}
    report = {"version": predictor.version}
    for split in ("train", "valid", "test"):
        overlap = []
        duplicates = 0
        count = 0
        for path in sorted((root / split).glob("*.npz")):
            with np.load(path, allow_pickle=False) as record:
                image = record["image"]
                digest = hashlib.sha256(image.tobytes()).digest()
                if digest in seen:
                    if seen[digest] != split:
                        raise ValueError("Source images overlap across splits")
                    duplicates += 1
                    continue
                seen[digest] = split
                count += 1
                if split == "train":
                    continue
                target = np.zeros((160, 320), np.uint8)
                for key in record.files:
                    if key.startswith("p"):
                        cv2.fillPoly(target, [np.int32(record[key] * [320, 160])], 1)
                pred = predictor.probabilities(image) >= 0.5
                for p, y in zip(pred, (target[:, :160], target[:, 160:][:, ::-1])):
                    if not y.any():
                        continue
                    intersection = (p * y).sum()
                    overlap.append(
                        [
                            2 * intersection / (p.sum() + y.sum()),
                            intersection / (p | y).sum(),
                        ]
                    )
        if not count:
            raise ValueError("Missing " + split)
        report[split] = dict(unique_images=count, duplicates=duplicates)
        if split != "train":
            if not overlap:
                raise ValueError("No annotated regions")
            dice, iou = np.mean(overlap, axis=0)
            report[split].update(
                annotated_sides=len(overlap),
                region_dice=round(float(dice), 4),
                region_iou=round(float(iou), 4),
            )
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--model", type=Path, default=Path("weights/region.onnx"))
    args = parser.parse_args()
    print(json.dumps(evaluate(args.root, args.model), indent=2))
