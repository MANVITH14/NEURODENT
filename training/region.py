"""Train with real source-split canal region polygons, never tooth annotations."""

import argparse
from pathlib import Path
import random
import numpy as np
import cv2
import torch
from torch.utils.data import Dataset, DataLoader
from models.region import RegionNet
from utils.region import region_input


class Regions(Dataset):
    def __init__(self, folder, augment=False):
        self.samples = []
        self.augment = augment
        for path in sorted(folder.glob("*.npz")):
            with np.load(path, allow_pickle=False) as data:
                image = data["image"]
                if image.ndim != 2:
                    raise ValueError("Expected grayscale image")
                target = np.zeros((160, 320), np.uint8)
                for key in data.files:
                    if not key.startswith("p"):
                        continue
                    p = data[key]
                    if (
                        not np.isfinite(p).all()
                        or (p < -0.02).any()
                        or (p > 1.02).any()
                    ):
                        raise ValueError("Invalid polygon")
                    cv2.fillPoly(target, [np.int32(p * [320, 160])], 1)
                for x, y in zip(
                    region_input(image)[:, 0],
                    [target[:, :160], target[:, 160:][:, ::-1]],
                ):
                    if y.any():
                        self.samples.append((x.copy(), y.copy()))

    def __len__(self):
        return len(self.samples)

    def __getitem__(self, i):
        x, y = self.samples[i]
        if self.augment:
            m = cv2.getRotationMatrix2D(
                (80, 80), random.uniform(-9, 9), random.uniform(0.85, 1.15)
            )
            m[:, 2] += np.random.uniform(-12, 12, 2)
            x = cv2.warpAffine(x, m, (160, 160), borderMode=cv2.BORDER_REFLECT_101)
            y = cv2.warpAffine(y, m, (160, 160), flags=cv2.INTER_NEAREST)
            if random.random() < 0.5:
                x = cv2.GaussianBlur(x, (5, 5), random.uniform(0.5, 1.4))
            x = x * random.uniform(0.7, 1.3) + random.uniform(-0.25, 0.25)
        return torch.from_numpy(x[None]).float(), torch.from_numpy(y[None]).float()


@torch.inference_mode()
def evaluate(net, loader):
    net.eval()
    scores = []
    for x, y in loader:
        pred = net(x).sigmoid() >= 0.5
        scores.extend(
            (
                (2 * (pred * y).sum((1, 2, 3)))
                / (pred.sum((1, 2, 3)) + y.sum((1, 2, 3)))
            ).tolist()
        )
    return float(np.mean(scores))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("--epochs", type=int, default=30)
    p.add_argument("--out", type=Path, default=Path("weights/region.pt"))
    p.add_argument("--test", action="store_true")
    args = p.parse_args()
    torch.set_num_threads(2)
    cv2.setNumThreads(1)
    torch.manual_seed(17)
    np.random.seed(17)
    random.seed(17)
    net = RegionNet().to(memory_format=torch.channels_last)

    def loader(split):
        ds = Regions(args.root / split, split == "train")
        if not len(ds):
            raise ValueError("Missing " + split + " cases")
        print(split, len(ds), "annotated sides", flush=True)
        return DataLoader(ds, batch_size=12, shuffle=split == "train")

    if args.test:
        net.load_state_dict(torch.load(args.out, map_location="cpu", weights_only=True))
        print("test region Dice", evaluate(net, loader("test")))
        return
    train, val = loader("train"), loader("valid")
    optim = torch.optim.AdamW(net.parameters(), lr=0.003)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(
        optim, args.epochs, eta_min=0.0001
    )
    best = -1
    for epoch in range(args.epochs):
        net.train()
        for x, y in train:
            optim.zero_grad(set_to_none=True)
            logits = net(x.contiguous(memory_format=torch.channels_last))
            a = logits.sigmoid()
            overlap = (2 * (a * y).sum((1, 2, 3)) + 1) / (
                a.sum((1, 2, 3)) + y.sum((1, 2, 3)) + 1
            )
            loss = (
                torch.nn.functional.binary_cross_entropy_with_logits(logits, y)
                + 1
                - overlap.mean()
            )
            loss.backward()
            optim.step()
        sched.step()
        score = evaluate(net, val)
        print(epoch + 1, "validation region Dice", score, flush=True)
        if score > best:
            best = score
            torch.save(net.state_dict(), args.out)


if __name__ == "__main__":
    main()
