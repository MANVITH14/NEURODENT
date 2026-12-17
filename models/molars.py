"""OpenCV CPU inference for lower third molar candidates."""

import hashlib
from pathlib import Path

import cv2
import numpy as np

from utils.third_molar import SIZE, patches
from utils.wisdom import tooth_side


class MolarPredictor:
    def __init__(self, path: Path):
        self.version = "D2-" + hashlib.sha256(path.read_bytes()).hexdigest()[:12]
        self.net = cv2.dnn.readNetFromONNX(str(path))

    def probabilities(self, inputs):
        maps = []
        for scale in (1.0, 0.92, 1.08):
            transform = cv2.getRotationMatrix2D((SIZE / 2, SIZE / 2), 0, scale)
            batch = np.stack(
                [
                    cv2.warpAffine(
                        x, transform, (SIZE, SIZE), borderMode=cv2.BORDER_REFLECT_101
                    )
                    for x in inputs
                ]
            )
            self.net.setInput(batch[:, None])
            logits = self.net.forward()
            exp = np.exp(logits - logits.max(axis=1, keepdims=True))
            prob = exp[:, 4] / exp.sum(axis=1)
            maps.append(
                np.stack(
                    [
                        cv2.warpAffine(
                            p,
                            transform,
                            (SIZE, SIZE),
                            flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
                        )
                        for p in prob
                    ]
                )
            )
        return np.mean(maps, axis=0)

    @staticmethod
    def candidate(prob):
        """Return only the strongest non-truncated, tooth-sized component."""
        smooth = cv2.GaussianBlur(prob, (3, 3), 0.65)
        contours, _ = cv2.findContours(
            (smooth > 0.4).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )
        best = None
        for contour in contours:
            area = cv2.contourArea(contour)
            x, y, w, h = cv2.boundingRect(contour)
            if (
                not 85 <= area <= 1350
                or min(w, h) < 7
                or min(x, y) < 1
                or max(x + w, y + h) >= SIZE
            ):
                continue
            support = np.zeros_like(prob, np.uint8)
            cv2.fillPoly(support, [contour], 1)
            score = float(prob[support > 0].mean())
            rank = area * score
            if best is None or rank > best[0]:
                best = (rank, score, contour)
        return best

    def __call__(self, im, threshold=0.8):
        if (
            min(im.shape) < 200
            or im.shape[1] < 480
            or not 1.25 <= im.shape[1] / im.shape[0] <= 3.5
            or cv2.meanStdDev(im)[1].item() < 8
        ):
            return []
        crops = list(patches(im))
        results = []
        for prob, (_, origin, step, right) in zip(
            self.probabilities([c[0] for c in crops]), crops
        ):
            found = self.candidate(prob)
            if found is None or found[1] < threshold:
                continue
            _, score, contour = found
            polygon = cv2.approxPolyDP(contour, 0.65, True).reshape(-1, 2)
            points = (polygon + 0.5) * step + origin - 0.5
            if right:
                points[:, 0] = im.shape[1] - 1 - points[:, 0]
            outline = np.rint(points).astype(int).tolist()
            try:
                side = tooth_side(outline, im.shape)
            except ValueError:
                continue
            results.append(
                dict(
                    side=side,
                    outline=outline,
                    source="AI candidate",
                    mask_score=round(score, 4),
                    tooth_model=self.version,
                )
            )
        return results
