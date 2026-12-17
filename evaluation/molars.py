"""Evaluate exported tooth masks against original-resolution D2 outlines."""

import argparse
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np

from models.molars import MolarPredictor


def evaluate(folder, model, split, thresholds):
    observations = []
    hashes = {}
    for path in sorted((folder / "img").glob("*.jpg")):
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).digest()
        if digest in hashes:
            continue
        i = int(path.stem)
        hashes[digest] = i
        if i % 10 != (1 if split == "test" else 0):
            continue
        annotation = json.loads((folder / "ann" / (path.name + ".json")).read_text())
        im = cv2.imdecode(np.frombuffer(raw, np.uint8), 0)
        assert im.shape == (annotation["size"]["height"], annotation["size"]["width"])
        if not annotation["objects"]:
            continue
        truth = np.zeros_like(im)
        for obj in annotation["objects"]:
            if obj["classTitle"] in ("17", "32"):
                cv2.fillPoly(truth, [np.int32(obj["points"]["exterior"])], 1)
        predictions = {p["side"]: p for p in model(im, threshold=0)}
        mid = im.shape[1] // 2
        for side, actual in (
            ("image left", truth[:, :mid]),
            ("image right", truth[:, mid:]),
        ):
            estimate = np.zeros_like(actual)
            p = predictions.get(side)
            if p:
                cv2.fillPoly(
                    estimate,
                    [np.int32(p["outline"])],
                    1,
                    offset=(-mid if side == "image right" else 0, 0),
                )
            observations.append(
                (
                    p["mask_score"] if p else -1,
                    cv2.countNonZero(actual),
                    cv2.countNonZero(estimate),
                    cv2.countNonZero(actual & estimate),
                )
            )
    score, gt, pred, intersection = np.array(observations).T
    print(
        model.version,
        split,
        len(gt) // 2,
        "scans",
        int((gt > 0).sum()),
        "positive sides",
    )
    for t in thresholds:
        accept = score >= t
        hit = accept & (gt > 0)
        tp = int(hit.sum())
        fp = int((accept & (gt == 0)).sum())
        fn = int(((~accept) & (gt > 0)).sum())
        dice = 2 * (intersection * accept).sum() / max(1, (gt + pred * accept).sum())
        matched = int((accept & (3 * intersection >= pred + gt)).sum())
        print(
            f"threshold {t:.2f} TP {tp} FP {fp} FN {fn} precision {tp/max(tp+fp,1):.3f} recall {tp/max(tp+fn,1):.3f} | pooled Dice {dice:.3f} | IoU>=0.5 matched {matched}"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--model", type=Path, default=Path("weights/molars.onnx"))
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args()
    cv2.setNumThreads(1)
    evaluate(
        args.folder,
        MolarPredictor(args.model),
        "test" if args.test else "valid",
        (
            [0.8]
            if args.test
            else [0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90]
        ),
    )
