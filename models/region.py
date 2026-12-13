"""Small bilateral OPG region localizer. The same filters process both sides."""
import torch
from torch import nn


def block(inputs, outputs):
    return nn.Sequential(
        nn.Conv2d(inputs, outputs, 3, padding=1, bias=False),
        nn.BatchNorm2d(outputs),
        nn.SiLU(),
        nn.Conv2d(outputs, outputs, 3, padding=1, bias=False),
        nn.BatchNorm2d(outputs),
        nn.SiLU(),
    )


class RegionNet(nn.Module):
    def __init__(self):
        super().__init__()
        self.encoder = nn.ModuleList(
            block(a, b) for a, b in [(1, 8), (8, 16), (16, 32), (32, 48), (48, 64)]
        )
        self.decoder = nn.ModuleList(
            block(a + b, b) for a, b in [(64, 48), (48, 32), (32, 16), (16, 8)]
        )
        self.output = nn.Conv2d(8, 1, 1)

    def forward(self, x):
        saved = []
        for i, layer in enumerate(self.encoder):
            if i:
                x = nn.functional.max_pool2d(x, 2)
            x = layer(x)
            saved.append(x)
        for skip, layer in zip(saved[-2::-1], self.decoder):
            x = nn.functional.interpolate(x, scale_factor=2, mode="nearest")
            x = layer(torch.cat((skip, x), 1))
        return self.output(x)
