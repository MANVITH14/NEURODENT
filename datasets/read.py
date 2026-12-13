"""Convert reviewed clinical annotations into binary masks and named point lists."""

import csv, json, sys
from pathlib import Path
from functools import lru_cache
import cv2, numpy as np
from defusedxml import ElementTree
from utils.image import CFG, decode


@lru_cache(2)
def document(path):
    return json.loads(path.read_text(encoding="utf8"))


def parse(path: Path, fmt: str, image: Path, shape: tuple, cfg: dict = CFG):
    h, w = shape
    mask = np.zeros(shape, np.uint8)
    marks = []
    seen = set()

    def add(label, points, kind="polygon"):
        label = cfg["aliases"].get(str(label), str(label))
        seen.add(label)
        if label not in cfg["canal"] + cfg["labels"]:
            return
        p = np.asarray(points, float).reshape(-1, 2)
        if (
            not len(p)
            or not np.isfinite(p).all()
            or (p < 0).any()
            or (p > [w, h]).any()
        ):
            raise ValueError(f"Invalid coordinates in {path}")
        if label in cfg["canal"]:
            if kind == "line" and cfg.get("line_width_px"):
                cv2.polylines(mask, [np.int32(p)], False, 255, cfg["line_width_px"])
            elif kind == "polygon" and len(p) >= 3:
                cv2.fillPoly(mask, [np.int32(p)], 255)
            else:
                raise ValueError(
                    "Canal supervision requires polygons or masks. Set line_width_px only for reviewed centerline labels."
                )
        else:
            xy = (p.min(0) + p.max(0)) / 2 if kind == "box" else p.mean(0)
            marks.append(dict(name=label, xy=np.minimum(xy, [w - 1, h - 1]).tolist()))

    if fmt == "mask":
        raw = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
        if raw is None or raw.shape != shape:
            raise ValueError("Mask must be single channel and aligned")
        mask[np.isin(raw, cfg["mask_values"])] = 255
    elif fmt == "yolo":
        for row in path.read_text().splitlines():
            if not row.strip():
                continue
            k, *values = row.split()
            label = cfg["classes"][k]
            if len(values) == 4:
                add(label, np.array(values[:2], float) * [w, h], "point")
            elif len(values) == 7:
                if float(values[-1]) > 0:
                    add(label, np.array(values[4:6], float) * [w, h], "point")
            else:
                add(label, np.array(values, float).reshape(-1, 2) * [w, h])
    elif fmt == "voc":
        for obj in ElementTree.parse(path).findall("object"):
            box = obj.find("bndbox")
            if box is not None:
                add(
                    obj.findtext("name"),
                    [box.findtext(k) for k in ("xmin", "ymin", "xmax", "ymax")],
                    "box",
                )
            else:
                add(
                    obj.findtext("name"),
                    [
                        [p.findtext("x"), p.findtext("y")]
                        for p in obj.findall("polygon/pt")
                    ],
                )
    elif fmt == "coco":
        d = document(path)
        matches = [i for i in d["images"] if Path(i["file_name"]).name == image.name]
        if len(matches) != 1:
            raise ValueError("Ambiguous COCO image")
        cats = {i["id"]: i for i in d["categories"]}
        for obj in d["annotations"]:
            if obj["image_id"] != matches[0]["id"]:
                continue
            cat = cats[obj["category_id"]]
            name = cat["name"]
            if obj.get("keypoints"):
                for key, (x, y, v) in zip(
                    cat.get("keypoints", [name]),
                    np.array(obj["keypoints"]).reshape(-1, 3),
                ):
                    if v:
                        add(key, [[x, y]], "point")
            elif obj.get("segmentation"):
                if isinstance(obj["segmentation"], dict):
                    from pycocotools import mask as coco

                    rle = obj["segmentation"]
                    if isinstance(rle["counts"], list):
                        rle = coco.frPyObjects(rle, h, w)
                    if cfg["aliases"].get(name, name) in cfg["canal"]:
                        mask[coco.decode(rle) > 0] = 255
                else:
                    for poly in obj["segmentation"]:
                        add(name, poly)
            else:
                x, y, a, b = obj["bbox"]
                add(name, [[x, y], [x + a, y + b]], "box")
    elif fmt == "labelme":
        for obj in document(path)["shapes"]:
            kind = obj.get("shape_type", "polygon")
            add(
                obj["label"],
                obj["points"],
                {"linestrip": "line", "rectangle": "box"}.get(kind, kind),
            )
    elif fmt == "supervisely":
        d = document(path)
        if (d["size"]["height"], d["size"]["width"]) != shape:
            raise ValueError("Image dimensions disagree")
        for obj in d["objects"]:
            add(obj["classTitle"], obj["points"]["exterior"], obj["geometryType"])
    elif fmt == "manual":
        d = document(path)
        for poly in d["polygons"]:
            add(cfg["canal"][0], poly)
        for m in d["marks"]:
            add(m["name"], [m["xy"]], "point")
    else:
        raise ValueError(f"Unknown format {fmt}")
    return mask, marks, seen


def load(row: dict):
    path = Path(row["image"])
    im = decode(path.read_bytes(), path.suffix)
    mask, marks, seen = parse(Path(row["annotation"]), row["format"], path, im.shape)
    if row.get("mask"):
        mask = parse(Path(row["mask"]), "mask", path, im.shape)[0]
    return im, mask, marks, seen


def manifest(filename):
    with open(filename, encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    subjects = {}
    images = set()
    for row in rows:
        group = row["patient"].strip()
        if (
            not group
            or row["split"] not in ("train", "val", "test")
            or subjects.setdefault(group, row["split"]) != row["split"]
        ):
            raise ValueError("Check patient split leakage")
        image = Path(row["image"]).resolve()
        if image in images:
            raise ValueError("Duplicate image")
        images.add(image)
    if not rows:
        raise ValueError("No records")
    return rows


if __name__ == "__main__":
    from collections import Counter

    seen = Counter()
    marks = Counter()
    masks = 0
    rows = manifest(sys.argv[1])
    for row in rows:
        im, mask, pts, found = load(row)
        seen.update(found)
        marks.update(p["name"] for p in pts)
        masks += int(mask.any())
    print(
        dict(
            images=len(rows),
            source_classes=dict(seen),
            matched_landmarks=dict(marks),
            canal_masks=masks,
        )
    )
