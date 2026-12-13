"""Experimental OPG canal localization followed by image-based boundary estimation."""

from pathlib import Path
import hashlib
import cv2
import numpy as np
from scipy.ndimage import gaussian_filter1d

from utils.region import region_input


def trace(image: np.ndarray, likelihood: np.ndarray):
    """Find a smooth low-intensity band with brighter margins in the learned region."""
    count, labels, stats, _ = cv2.connectedComponentsWithStats(
        (likelihood > 0.5).astype("uint8")
    )
    if count < 2:
        return None
    idx = 1 + np.argmax(stats[1:, cv2.CC_STAT_AREA])
    component = labels == idx
    area = component.mean()
    if not 0.012 < area < 0.28:
        return None
    xy = np.argwhere(component)[:, ::-1].astype(np.float32)
    center, axes, values = cv2.PCACompute2(xy, mean=None)
    if values[0, 0] < 2.0 * values[1, 0]:
        return None
    axis = axes[0] * (1 if axes[0, 0] >= 0 else -1)
    normal = np.array([-axis[1], axis[0]], np.float32)
    lo, hi = np.percentile((xy - center) @ axis, [2, 98])
    if hi - lo < 50:
        return None
    # Sample cross sections perpendicular to the region's long axis.
    x = np.arange(lo, hi, 1, dtype=np.float32)
    y = np.arange(-80, 81, dtype=np.float32)
    grid = center + x[:, None, None] * axis + y[None, :, None] * normal

    def sample(im):
        return cv2.remap(
            im, grid, None, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT
        )

    weights = sample(likelihood * component)
    prior = (weights @ y) / np.maximum(weights.sum(1), 1e-6)
    prior = gaussian_filter1d(prior, 6)
    smoothed = cv2.GaussianBlur(image.astype(np.float32), (0, 0), 1.3)
    strip = sample(smoothed)
    strip = gaussian_filter1d(strip, 2, axis=0)
    # Compare the center to paired margins at multiple scales. A single bright
    # cortex or tooth edge alone receives a low score.
    scale = max(
        1.0,
        float(np.std((strip - gaussian_filter1d(strip, 5, axis=1))[weights > 0.15])),
    )
    contrasts = []
    radii = np.arange(2, 12)
    for r in radii:
        left = np.roll(strip, r, axis=1) - strip
        right = np.roll(strip, -r, axis=1) - strip
        contrasts.append(
            (np.minimum(left, right) + 0.2 * (left + right)) / scale / np.sqrt(r)
        )
    contrast = np.stack(contrasts)
    evidence = contrast.max(0)
    cost = (
        1.1 * np.clip(evidence, -1, 1)
        + weights * 0.25
        - 0.002 * (y[None, :] - prior[:, None]) ** 2
    )
    cost[:, :12] = cost[:, -12:] = -1e4
    cost[weights < 0.15] = -1e4
    # Dynamic programming chooses a continuous trajectory, penalizing jumps.
    steps = np.arange(-2, 3)
    prev = cost[0]
    back = []
    for row in cost[1:]:
        options = np.stack([np.roll(prev, d) - 0.13 * d * d for d in steps])
        back.append(steps[options.argmax(0)])
        prev = row + options.max(0)
    path = [int(prev.argmax())]
    for row in reversed(back):
        path.append(path[-1] - row[path[-1]])
    cols = np.array(path[::-1])
    if cols.min() < 12 or cols.max() >= len(y) - 12:
        return None
    rows = np.arange(len(cols))
    support = evidence[rows, cols]
    if (support > 0.12).mean() < 0.35 or (weights[rows, cols] > 0.15).mean() < 0.9:
        return None
    offsets = gaussian_filter1d(y[cols], 7)
    cols = np.rint(offsets - y[0]).astype(int)
    # Locate the strongest outward gradient on either side of the estimated
    # center. The localization boxes themselves are never used as diameters.
    gradient = np.gradient(strip, axis=1)
    limits = []
    for sign in [-1, 1]:
        scores = sign * gradient[rows[:, None], cols[:, None] + sign * radii]
        radius = gaussian_filter1d(radii[scores.argmax(1)].astype(float), 6)
        edge = center + x[:, None] * axis + (offsets + sign * radius)[:, None] * normal
        limits.append(edge)
    border = max(
        cv2.findContours(
            component.astype("uint8"), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )[0],
        key=cv2.contourArea,
    )
    contour = cv2.approxPolyDP(border, 1, True).reshape(-1, 2)
    return (
        np.concatenate((limits[0], limits[1][::-1])),
        contour,
        dict(
            region_score=round(float(likelihood[component].mean()), 3),
            contrast_support=round(float((support > 0.12).mean()), 3),
        ),
    )


class RegionPredictor:
    def __init__(self, path: Path):
        self.version = (
            "OPG-region-" + hashlib.sha256(path.read_bytes()).hexdigest()[:10]
        )
        self.net = cv2.dnn.readNetFromONNX(str(path))

    def probabilities(self, im: np.ndarray) -> np.ndarray:
        """Average predictions aligned back from three scanner field-of-view scales."""
        samples = region_input(im)[:, 0]
        predictions = []
        for scale in (1.0, 0.9, 1.1):
            m = cv2.getRotationMatrix2D((80, 80), 0, scale)
            inputs = np.stack(
                [
                    cv2.warpAffine(x, m, (160, 160), borderMode=cv2.BORDER_REFLECT_101)
                    for x in samples
                ]
            )
            self.net.setInput(inputs[:, None])
            logits = self.net.forward().reshape(2, 160, 160)
            prob = 1 / (1 + np.exp(-np.clip(logits, -30, 30)))
            predictions.append(
                np.stack(
                    [
                        cv2.warpAffine(
                            p,
                            m,
                            (160, 160),
                            flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
                        )
                        for p in prob
                    ]
                )
            )
        return np.mean(predictions, axis=0)

    def __call__(self, im: np.ndarray):
        h, w = im.shape
        if (
            w < 480
            or h < 200
            or not 1.25 <= w / h <= 3.5
            or cv2.meanStdDev(im)[1].item() < 8
        ):
            raise ValueError(
                "Use a full, uncropped panoramic X-ray with visible contrast."
            )
        prob = self.probabilities(im)
        mask = np.zeros_like(im)
        findings = []
        for i, side in enumerate(["image left", "image right"]):
            half = im[:, : w // 2] if i == 0 else im[:, w // 2 :][:, ::-1]
            grid = cv2.resize(half, (384, 384), interpolation=cv2.INTER_AREA)
            result = trace(grid, cv2.resize(prob[i], (384, 384)))
            if result is None:
                continue
            polygon, contour, details = result
            polygon = (polygon + 0.5) * [half.shape[1] / 384, h / 384] - 0.5
            contour = (contour + 0.5) * [half.shape[1] / 384, h / 384] - 0.5
            if i:
                polygon[:, 0] = w - 1 - polygon[:, 0]
                contour[:, 0] = w - 1 - contour[:, 0]
            cv2.fillPoly(mask, [np.rint(polygon).astype(np.int32)], 255)
            findings.append(
                dict(side=side, boundary=contour.round(1).tolist(), **details)
            )
        if not findings:
            raise ValueError(
                "No supported canal trace found. Use a clear panoramic scan or trace manually."
            )
        return (
            mask,
            [],
            dict(
                regions=findings,
                method="AI region localization with image-based margin estimates",
                experimental=True,
            ),
        )
