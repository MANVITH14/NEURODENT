import torch
from torch import nn
import torch.nn.functional as F


def block(a: int, b: int):
    return nn.Sequential(
        nn.Conv2d(a, b, 3, padding=1, bias=False),
        nn.GroupNorm(8, b),
        nn.SiLU(),
        nn.Conv2d(b, b, 3, padding=1, bias=False),
        nn.GroupNorm(8, b),
        nn.SiLU(),
    )


class Gate(nn.Module):
    def __init__(self, n: int):
        super().__init__()
        self.up = nn.ConvTranspose2d(2 * n, n, 2, 2)
        self.gate = nn.Sequential(
            nn.Conv2d(n * 2, n // 2, 1),
            nn.ReLU(),
            nn.Conv2d(n // 2, 1, 1),
            nn.Sigmoid(),
        )
        self.fuse = block(2 * n, n)

    def forward(self, x, skip):
        x = self.up(x)
        attention = self.gate(torch.cat([x, skip], 1))
        return self.fuse(torch.cat([x, skip * attention], 1))


class AttentionUNet(nn.Module):
    def __init__(self):
        super().__init__()
        dims = [16, 32, 64, 128, 256]
        self.down = nn.ModuleList(block(a, b) for a, b in zip([1] + dims, dims))
        self.up = nn.ModuleList(Gate(n) for n in reversed(dims[:-1]))
        self.output = nn.Conv2d(16, 1, 1)

    def forward(self, x):
        skips = []
        for i, layer in enumerate(self.down):
            x = layer(F.max_pool2d(x, 2) if i else x)
            skips.append(x)
        for layer, skip in zip(self.up, skips[-2::-1]):
            x = layer(x, skip)
        return self.output(x)


def loss(logits, target):
    pred = logits.float().sigmoid()
    axes = (1, 2, 3)
    dice = (2 * (pred * target).sum(axes) + 1) / (pred.sum(axes) + target.sum(axes) + 1)
    return F.binary_cross_entropy_with_logits(logits, target) + 1 - dice.mean()
