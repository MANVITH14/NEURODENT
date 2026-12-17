"""Train lower third molar segmentation on paired Universal-numbered D2 contours."""

import argparse
import hashlib
import json
from pathlib import Path
import random
import time

import cv2
import numpy as np
import torch
from torch.utils.data import Dataset, DataLoader

from models.region import RegionNet
from utils.third_molar import SIZE, patches


def samples(folder, split, limit=598):
    seen = set()
    for path in sorted((folder / "img").glob("*.jpg")):
        i = int(path.stem)
        if i > limit:
            continue
        ann = folder / "ann" / (path.name + ".json")
        if not ann.is_file():
            continue
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).digest()
        if digest in seen:
            continue
        seen.add(digest)
        if ("test" if i % 10 == 1 else "valid" if i % 10 == 0 else "train") != split:
            continue
        j = json.loads(ann.read_text())
        im = cv2.imdecode(np.frombuffer(raw, np.uint8), 0)
        if im.shape != (j["size"]["height"], j["size"]["width"]) or not j["objects"]:
            continue
        for x, origin, step, right in patches(im):
            mask = np.zeros_like(x, dtype=np.uint8)
            for obj in j["objects"]:
                n = int(obj["classTitle"])
                label = (
                    4 if n in (17, 32) else 3 if n in (18, 31) else 2 if n > 16 else 1
                )
                p = np.array(obj["points"]["exterior"], np.float32)
                if right:
                    p[:, 0] = im.shape[1] - 1 - p[:, 0]
                pts = np.int32(np.rint((p - origin + 0.5) / step - 0.5))
                cv2.fillPoly(mask, [pts], label)
            yield x, mask


class Molars(Dataset):
    def __init__(self, folder, split, limit):
        self.items = list(samples(folder, split, limit))
        self.train = split == "train"
        print(
            split,
            len(self.items),
            "sides",
            sum((m == 4).any() for x, m in self.items),
            "positive",
            flush=True,
        )

    def __len__(self):
        return len(self.items)

    def __getitem__(self, i):
        x, y = self.items[i]
        if self.train:
            m = cv2.getRotationMatrix2D(
                (SIZE / 2, SIZE / 2),
                random.uniform(-10, 10),
                random.uniform(0.84, 1.17),
            )
            m[:, 2] += np.random.uniform(-7, 7, 2)
            x = cv2.warpAffine(x, m, (SIZE, SIZE), borderMode=cv2.BORDER_REFLECT_101)
            y = cv2.warpAffine(y, m, (SIZE, SIZE), flags=cv2.INTER_NEAREST)
            if random.random() < 0.35:
                x = cv2.GaussianBlur(x, (5, 5), random.uniform(0.45, 1.05))
            x = x * random.uniform(0.75, 1.3) + random.uniform(-0.3, 0.3)
        return torch.from_numpy(x[None]).float(), torch.from_numpy(y).long()


def network():
    model = RegionNet()
    model.output = torch.nn.Conv2d(8, 5, 1)
    return model


def main():
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("--limit", type=int, default=598)
    p.add_argument("--epochs", type=int, default=32)
    p.add_argument("--init")
    p.add_argument("--out", default="weights/molars.pt")
    args = p.parse_args()
    torch.set_num_threads(2)
    cv2.setNumThreads(1)
    random.seed(73)
    np.random.seed(73)
    torch.manual_seed(73)
    model = network().to(memory_format=torch.channels_last)
    if args.init:
        checkpoint = torch.load(args.init, map_location="cpu", weights_only=True)
        model.load_state_dict(
            {
                k: v
                for k, v in checkpoint.items()
                if v.shape == model.state_dict()[k].shape
            },
            strict=False,
        )
    train = DataLoader(
        Molars(args.folder, "train", args.limit), batch_size=16, shuffle=True
    )
    val = DataLoader(Molars(args.folder, "valid", args.limit), batch_size=16)
    opt = torch.optim.AdamW(model.parameters(), lr=0.003)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
        opt, args.epochs, eta_min=0.00015
    )
    ce = torch.nn.CrossEntropyLoss(weight=torch.tensor([0.5, 1.0, 1.0, 1.5, 2.0]))
    best = -1
    for epoch in range(args.epochs):
        start = time.monotonic()
        model.train()
        for x, y in train:
            opt.zero_grad(set_to_none=True)
            logits = model(x.contiguous(memory_format=torch.channels_last))
            prob = logits.softmax(1)[:, 4]
            mask = y == 4
            dice = (2 * (prob * mask).sum() + 1) / (prob.sum() + mask.sum() + 1)
            loss = ce(logits, y) + 1 - dice
            loss.backward()
            opt.step()
        scheduler.step()
        model.eval()
        stats = np.zeros(3)
        with torch.no_grad():
            for x, y in val:
                pred = model(x).softmax(1)[:, 4] > 0.5
                mask = y == 4
                stats += [int((pred & mask).sum()), int(pred.sum()), int(mask.sum())]
        score = 2 * stats[0] / max(1, stats[1] + stats[2])
        print(
            epoch + 1,
            "validation Dice",
            round(score, 4),
            "seconds",
            round(time.monotonic() - start, 2),
            flush=True,
        )
        if score > best:
            torch.save(model.state_dict(), args.out)
            best = score


if __name__ == "__main__":
    main()
