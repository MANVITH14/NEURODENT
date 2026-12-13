"""Fetch an authorized Drive subtree. Audit matching Supervisely pairs before assigning splits."""

import argparse, csv
from pathlib import Path


def main():
    p = argparse.ArgumentParser()
    p.add_argument("destination", type=Path)
    p.add_argument(
        "--folder", help="Drive folder URL containing reviewed de-identified data"
    )
    p.add_argument("--out", default="inventory.csv")
    args = p.parse_args()
    if args.folder:
        import gdown

        gdown.download_folder(
            url=args.folder, output=str(args.destination), use_cookies=False
        )
    with open(args.out, "x", newline="", encoding="utf8") as f:
        writer = csv.writer(f)
        writer.writerow(["image", "annotation", "format", "patient", "split", "mask"])
        for ann in args.destination.rglob("ann/*.json"):
            im = ann.parent.parent / "img" / ann.stem
            if im.is_file():
                writer.writerow([im, ann, "supervisely", "", "", ""])


if __name__ == "__main__":
    main()
