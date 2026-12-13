"""Prepare local OPG region labels from the v6 Dental X-Ray Panoramic Dataset."""

import argparse
import json
from pathlib import Path

import cv2
import numpy as np


def prepare(src: Path, out: Path):
    for split in ("train", "valid", "test"):
        catalog = json.loads(
            (src / "COCO" / "COCO" / "annotations" / f"{split}_coco.json").read_text()
        )
        category = next(
            c["id"] for c in catalog["categories"] if c["name"] == "Mandibular Canal"
        )
        ids = {
            a["image_id"]
            for a in catalog["annotations"]
            if a["category_id"] == category
        }
        folder = src / "YOLO" / "YOLO" / split
        dest = out / split
        dest.mkdir(parents=True, exist_ok=False)
        count = 0
        for item in catalog["images"]:
            if item["id"] not in ids:
                continue
            name = Path(item["file_name"]).name
            image = cv2.imread(str(folder / "images" / name), cv2.IMREAD_GRAYSCALE)
            if image is None:
                raise ValueError(f"Missing image for {item['id']}")
            lines = (
                (folder / "labels" / Path(name).with_suffix(".txt"))
                .read_text()
                .splitlines()
            )
            regions = [
                np.asarray(row.split()[1:], np.float32).reshape(-1, 2)
                for row in lines
                if row.startswith("5 ")
            ]
            if not regions or any(p.shape != (4, 2) for p in regions):
                raise ValueError("Check v6 class 5 annotations")
            np.savez_compressed(
                dest / f"{int(item['id'])}.npz",
                image=image,
                **{f"p{i}": p for i, p in enumerate(regions)},
            )
            count += 1
        print(split, count)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    prepare(args.source, args.output)
