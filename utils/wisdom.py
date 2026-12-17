"""Projected lower third-molar separation on the original OPG pixel grid."""

import cv2
import numpy as np
from scipy.spatial import cKDTree


def tooth_side(points: list, shape: tuple) -> str:
    """Validate a simple, single-side polygon before rasterization."""
    h, w = shape
    if not 3 <= len(points) <= 256 or any(
        not (0 <= x < w and 0 <= y < h) for x, y in points
    ):
        raise ValueError("Outline the tooth with 3 to 256 points inside the image.")
    sides = {x < w // 2 for x, _ in points}
    if len(sides) != 1:
        raise ValueError("Outline one lower wisdom tooth at a time on one image side.")
    if len(set(map(tuple, points))) != len(points):
        raise ValueError("Remove duplicate points. The outline closes automatically.")

    def cross(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    edges = list(zip(points, points[1:] + points[:1]))
    for i, (a, b) in enumerate(edges):
        for c, d in edges[i + 1 :]:
            if b == c or a == d:
                continue
            if any(
                max(a[k], b[k]) < min(c[k], d[k]) or max(c[k], d[k]) < min(a[k], b[k])
                for k in (0, 1)
            ):
                continue
            if (
                cross(a, b, c) * cross(a, b, d) <= 0
                and cross(c, d, a) * cross(c, d, b) <= 0
            ):
                raise ValueError(
                    "The tooth outline crosses itself. Redraw its perimeter."
                )
    if cv2.contourArea(np.int32(points)) < 1:
        raise ValueError("Outline the entire tooth, including its roots.")
    return "image left" if sides.pop() else "image right"


def projected_gap(mask: np.ndarray, points: list) -> dict:
    """Minimum Euclidean distance between occupied pixel centers, including containment."""
    side = tooth_side(points, mask.shape)
    mid = mask.shape[1] // 2
    offset = 0 if side == "image left" else mid
    canal = mask[:, :mid] if not offset else mask[:, mid:]
    tooth = np.zeros(canal.shape, np.uint8)
    cv2.fillPoly(tooth, [np.int32(points)], 255, offset=(-offset, 0))
    result = dict(side=side, outline=points, distance_px=None, segment=None)
    if not cv2.countNonZero(canal):
        return dict(result, status="no_trace")

    def boundary(image):
        contours, _ = cv2.findContours(image, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
        return np.vstack(contours).reshape(-1, 2)

    overlap = cv2.bitwise_and(tooth, canal)
    if cv2.countNonZero(overlap):
        y, x = np.unravel_index(overlap.argmax(), overlap.shape)
        pt = [int(x) + offset, int(y)]
        result.update(status="overlap", distance_px=0, segment=[pt, pt])
    else:
        a, b = boundary(tooth), boundary(canal)
        distances, indices = cKDTree(b).query(a)
        i = distances.argmin()
        segment = np.array([a[i], b[indices[i]]])
        segment[:, 0] += offset
        result.update(
            status="separated",
            distance_px=round(float(distances[i]), 3),
            segment=segment.tolist(),
        )
    return result
