import argparse, logging, random, json, os
from pathlib import Path
import numpy as np
import cv2, torch
from torch.utils.data import Dataset, DataLoader
from torch.utils.tensorboard import SummaryWriter
from sklearn.model_selection import GroupKFold
import albumentations as A
from datasets.read import load, manifest
from models.canal import AttentionUNet, loss
from utils.image import CFG, preprocess
from evaluation.metrics import scores


class CanalDataset(Dataset):
    def __init__(self, rows, augment=False):
        self.rows = rows
        self.transforms = (
            A.Compose(
                [
                    A.Affine(
                        scale=(0.96, 1.04),
                        rotate=(-6, 6),
                        translate_percent=(-0.025, 0.025),
                        p=0.6,
                    ),
                    A.RandomBrightnessContrast(0.1, 0.15, p=0.5),
                    A.GaussianBlur(blur_limit=(3, 5), p=0.15),
                ]
            )
            if augment
            else None
        )

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, index):
        im, mask, _, _ = load(self.rows[index])
        if not mask.any():
            raise ValueError(f"No reviewed canal pixels in record {index}")
        size = tuple(CFG["size"])
        im = cv2.resize(preprocess(im, CFG["preprocess"]), size)
        mask = cv2.resize(mask, size, interpolation=cv2.INTER_NEAREST)
        if self.transforms:
            transformed = self.transforms(image=im, mask=mask)
            im, mask = transformed["image"], transformed["mask"]
        if not mask.any():
            raise ValueError("Canal disappeared after resize")
        return tuple(
            torch.from_numpy(np.ascontiguousarray(x)).float()[None] / 255
            for x in (im, mask)
        )


def split(rows, folds):
    if folds == 1:
        yield [r for r in rows if r["split"] == "train"], [
            r for r in rows if r["split"] == "val"
        ]
    else:
        pool = [r for r in rows if r["split"] != "test"]
        for train, val in GroupKFold(folds).split(
            pool, groups=[r["patient"] for r in pool]
        ):
            yield [pool[i] for i in train], [pool[i] for i in val]


def run_epoch(model, loader, device, opt=None, scaler=None):
    train = opt is not None
    model.train(train)
    total = 0
    dice = []
    with torch.set_grad_enabled(train):
        for x, y in loader:
            x, y = x.to(device), y.to(device)
            if train:
                opt.zero_grad(set_to_none=True)
            with torch.autocast(device_type=device, enabled=device == "cuda"):
                out = model(x)
                cost = loss(out, y)
            if not torch.isfinite(cost):
                raise FloatingPointError("Non-finite loss")
            if train:
                scaler.scale(cost).backward()
                scaler.step(opt)
                scaler.update()
            total += cost.item() * len(x)
            pred = out.detach().float().sigmoid() >= CFG["threshold"]
            dice.extend(
                (
                    2
                    * (pred * y).sum((1, 2, 3))
                    / (pred.sum((1, 2, 3)) + y.sum((1, 2, 3)))
                ).tolist()
            )
    return total / len(loader.dataset), float(np.mean(dice))


def fit(args, train, val, out):
    if not train or not val:
        raise ValueError("Need train and validation records")
    loaders = [
        DataLoader(
            CanalDataset(rows, augment),
            batch_size=args.batch,
            num_workers=args.workers,
            shuffle=augment,
            pin_memory=torch.cuda.is_available(),
        )
        for rows, augment in [(train, True), (val, False)]
    ]
    device = "cuda" if torch.cuda.is_available() else "cpu"
    net = AttentionUNet().to(device)
    model = torch.nn.DataParallel(net) if torch.cuda.device_count() > 1 else net
    opt = torch.optim.AdamW(model.parameters(), lr=args.lr)
    sched = torch.optim.lr_scheduler.ReduceLROnPlateau(opt, mode="max", patience=4)
    scaler = torch.amp.GradScaler(device, enabled=device == "cuda")
    start, wait, best = 0, 0, -1
    out.mkdir(parents=True, exist_ok=True)
    last = out / "last.pt"
    import hashlib

    fingerprint = hashlib.sha256(
        json.dumps([train, val], sort_keys=True).encode()
    ).hexdigest()
    if args.resume:
        state = torch.load(last, map_location=device, weights_only=True)
        if state["cfg"] != CFG or state["split"] != fingerprint:
            raise ValueError("Resume split or config mismatch")
        for k, m in [
            ("model", net),
            ("optimizer", opt),
            ("scheduler", sched),
            ("scaler", scaler),
        ]:
            m.load_state_dict(state[k])
        start, wait, best = state["epoch"] + 1, state["wait"], state["best"]
    elif last.exists():
        raise FileExistsError("Use --resume or choose a new output directory")
    with SummaryWriter(str(out)) as writer:
        for epoch in range(start, args.epochs):
            cost, dice = run_epoch(model, loaders[0], device, opt, scaler)
            valid, score = run_epoch(model, loaders[1], device)
            sched.step(score)
            for k, v in dict(
                train_loss=cost,
                train_dice=dice,
                val_loss=valid,
                val_dice=score,
                lr=opt.param_groups[0]["lr"],
            ).items():
                writer.add_scalar(k, v, epoch)
            logging.info("epoch %d val Dice %.5f", epoch, score)
            wait += 1
            if score > best:
                best = score
                wait = 0
                torch.save(
                    dict(
                        model=net.state_dict(),
                        cfg=CFG,
                        epoch=epoch,
                        best=best,
                        split=fingerprint,
                    ),
                    out / "best.pt",
                )
            torch.save(
                dict(
                    model=net.state_dict(),
                    cfg=CFG,
                    epoch=epoch,
                    best=best,
                    wait=wait,
                    optimizer=opt.state_dict(),
                    scheduler=sched.state_dict(),
                    scaler=scaler.state_dict(),
                    split=fingerprint,
                ),
                out / "tmp.pt",
            )
            os.replace(out / "tmp.pt", last)
            if wait >= args.patience:
                break
    return best


@torch.inference_mode()
def test(path, rows):
    state = torch.load(path, map_location="cpu", weights_only=True)
    if state["cfg"] != CFG:
        raise ValueError("Config mismatch")
    model = AttentionUNet()
    model.load_state_dict(state["model"])
    model.eval()
    values = []
    for r in rows:
        if r["split"] != "test":
            continue
        im, target, _, _ = load(r)
        if not target.any():
            raise ValueError("Missing test mask")
        x = cv2.resize(preprocess(im, CFG["preprocess"]), tuple(CFG["size"]))
        prob = (
            model(torch.from_numpy(x).float()[None, None] / 255).sigmoid()[0, 0].numpy()
        )
        values.append(
            scores(cv2.resize(prob, im.shape[::-1]) >= CFG["threshold"], target)
        )
    if not values:
        raise ValueError("No test set")
    print(
        json.dumps(
            dict(
                cases=values,
                means={
                    k: (
                        float(np.mean(v))
                        if (v := [r[k] for r in values if r[k] is not None])
                        else None
                    )
                    for k in values[0]
                },
            ),
            indent=2,
        )
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest")
    for k, v in dict(
        epochs=100,
        folds=1,
        batch=4,
        workers=0,
        patience=15,
        lr=0.0003,
        seed=42,
        out="runs/canal",
    ).items():
        parser.add_argument("--" + k, type=type(v), default=v)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--test")
    a = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    random.seed(a.seed)
    np.random.seed(a.seed)
    torch.manual_seed(a.seed)
    rows = manifest(a.manifest)
    if a.test:
        return test(a.test, rows)
    results = [
        fit(a, tr, va, Path(a.out) / f"fold{i}")
        for i, (tr, va) in enumerate(split(rows, a.folds))
    ]
    print(json.dumps(dict(validation_dice=results, mean=float(np.mean(results)))))


if __name__ == "__main__":
    main()
