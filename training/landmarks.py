import argparse, json
from pathlib import Path
import yaml, cv2, numpy as np
from scipy.optimize import linear_sum_assignment
from ultralytics import YOLO
from datasets.read import load, manifest
from utils.image import CFG, preprocess
from training.segmentation import split


def prepare(root, sets):
    for subset, rows in sets.items():
        if subset != "test" and not rows:
            raise ValueError("Empty " + subset)
        for name in ["images", "labels"]:
            (root / name / subset).mkdir(parents=True, exist_ok=True)
        for i, r in enumerate(rows):
            im, _, points, _ = load(r)
            if not points:
                raise ValueError(f"No matched landmarks in {subset} record {i}")
            h, w = im.shape
            labels = []
            for p in points:
                x, y = np.array(p["xy"]) / [w, h]
                dx = CFG["box_fraction"] / 2
                dy = dx * w / h
                a, b = max(0, x - dx), max(0, y - dy)
                c, d = min(1, x + dx), min(1, y + dy)
                labels.append(
                    f"{CFG['labels'].index(p['name'])} {(a+c)/2} {(b+d)/2} {c-a} {d-b} {x} {y} 2"
                )
            if not cv2.imwrite(
                str(root / "images" / subset / f"{i}.png"),
                preprocess(im, CFG["preprocess"]),
            ):
                raise IOError("Cannot write image")
            (root / "labels" / subset / f"{i}.txt").write_text("\n".join(labels))
    spec = root / "data.yaml"
    spec.write_text(
        yaml.safe_dump(
            dict(
                path=str(root.resolve()),
                names=CFG["labels"],
                kpt_shape=[1, 3],
                flip_idx=[0],
                **{s: f"images/{s}" for s in sets if sets[s]},
            )
        )
    )
    return str(spec.resolve())


def evaluate(model, spec, rows, device):
    if not rows:
        raise ValueError("Missing test set")
    result = model.val(data=spec, split="test", device=device, imgsz=max(CFG["size"]))
    correct = total = 0
    for r in rows:
        im, _, points, _ = load(r)
        src = cv2.cvtColor(preprocess(im, CFG["preprocess"]), cv2.COLOR_GRAY2BGR)
        pred = model.predict(src, imgsz=max(CFG["size"]), device=device, verbose=False)[
            0
        ]
        total += len(points)
        for k, name in enumerate(CFG["labels"]):
            true = np.array([p["xy"] for p in points if p["name"] == name])
            if not len(true) or pred.keypoints is None:
                continue
            guessed = pred.keypoints.data[pred.boxes.cls == k, 0].cpu().numpy()
            guessed = guessed[guessed[:, 2] >= 0.5, :2]
            dist = np.linalg.norm(true[:, None, :] - guessed[None, :, :], axis=-1)
            pairs = linear_sum_assignment(dist)
            correct += int((dist[pairs] <= 0.02 * im.shape[1]).sum())
    print(
        json.dumps(
            {
                **{k: float(v) for k, v in result.results_dict.items()},
                "pck_2pct_width": correct / total,
            }
        )
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("manifest")
    p.add_argument("--device", default="cpu")
    p.add_argument("--folds", type=int, default=1)
    p.add_argument("--epochs", type=int, default=100)
    p.add_argument("--model", default="yolo11n-pose.yaml")
    p.add_argument("--test")
    p.add_argument("--resume", action="store_true")
    p.add_argument("--out", default="runs/landmarks")
    a = p.parse_args()
    rows = manifest(a.manifest)
    for i, (train, val) in enumerate(split(rows, a.folds)):
        root = Path(a.out).resolve() / f"fold{i}"
        run = root / "fit"
        if a.resume:
            YOLO(str(run / "weights/last.pt")).train(resume=True, device=a.device)
            continue
        if run.exists() and not a.test:
            raise FileExistsError("Choose a new --out or use --resume")
        sets = dict(
            train=train, val=val, test=[r for r in rows if r["split"] == "test"]
        )
        folder = root / ("testing" if a.test else "prepared")
        if folder.exists():
            import tempfile

            folder = Path(tempfile.mkdtemp(dir=root))
        spec = prepare(folder, sets)
        if a.test:
            return evaluate(YOLO(a.test), spec, sets["test"], a.device)
        YOLO(a.model).train(
            data=spec,
            project=str(root),
            name="fit",
            epochs=a.epochs,
            device=a.device,
            imgsz=max(CFG["size"]),
            amp=True,
            patience=15,
            cos_lr=True,
            fliplr=0,
            mosaic=0,
            scale=0.1,
            translate=0.03,
            degrees=5,
            seed=42,
        )


if __name__ == "__main__":
    main()
