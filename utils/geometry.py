import cv2
import numpy as np
import networkx as nx
from scipy.interpolate import splprep, splev
from scipy.ndimage import distance_transform_edt
from skimage.morphology import skeletonize


def bezier(points):
    """Least squares cubic Bézier control points with fixed endpoints."""
    t = np.linspace(0, 1, len(points))[:, None]
    basis = np.hstack([3 * t * (1 - t) ** 2, 3 * t**2 * (1 - t)])
    residual = points - (1 - t) ** 3 * points[0] - t**3 * points[-1]
    interior = np.linalg.lstsq(basis, residual, rcond=None)[0]
    return np.vstack([points[0], interior, points[-1]]).round(3).tolist()


def describe(mask: np.ndarray, marks: list, gap: int = 0) -> tuple:
    """Image plane coordinates. Length includes all graph edges. Width sampled on trunk."""
    if gap:
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * gap + 1,) * 2)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
    sk = skeletonize(mask > 0)
    if sk.sum() > 50000:
        raise ValueError("Too many skeleton pixels. Check segmentation.")
    g = nx.Graph()
    for y, x in zip(*np.where(sk)):
        for dx, dy in [(0, 1), (1, 0), (1, 1), (-1, 1)]:
            a, b = x + dx, y + dy
            if 0 <= a < sk.shape[1] and b < sk.shape[0] and sk[b, a]:
                if dx and dy and (sk[b, x] or sk[y, a]):
                    continue
                g.add_edge(
                    (int(x), int(y)), (int(a), int(b)), weight=float(np.hypot(dx, dy))
                )
    radii = distance_transform_edt(mask)
    paths = []

    def rnd(v):
        return round(float(v), 4)

    components = sorted(nx.connected_components(g), key=len, reverse=True)
    if len(components) > 100:
        raise ValueError("Fragmented mask. Review the segmentation.")
    for nodes in components:
        if len(nodes) < 4:
            continue
        sub = g.subgraph(nodes)

        def far(p):
            d = nx.single_source_dijkstra_path_length(sub, p)
            return max(d, key=d.get)

        a = far(min(nodes))
        b = far(a)
        pts = np.array(
            nx.shortest_path(sub, min(a, b), max(a, b), weight="weight"), float
        )
        if len(pts) < 4:
            continue
        curve = np.array(
            splev(np.linspace(0, 1, len(pts)), splprep(pts.T, s=len(pts) * 0.6)[0])
        ).T
        curve = np.clip(curve, 0, np.array(sk.shape[::-1]) - 1)
        d = np.gradient(curve, axis=0)
        dd = np.gradient(d, axis=0)
        k = (
            abs(d[:, 0] * dd[:, 1] - dd[:, 0] * d[:, 1])
            / np.maximum(np.linalg.norm(d, axis=1), 1e-6) ** 3
        )
        length = np.linalg.norm(np.diff(curve, axis=0), axis=1).sum()
        direction = curve[-1] - curve[0]
        w = 2 * radii[tuple(pts.astype(int).T[::-1])]
        distances = [
            dict(
                name=m["name"],
                distance_px=rnd(np.linalg.norm(curve - m["xy"], axis=1).min()),
            )
            for m in marks
        ]
        branches = [
            list(min(c))
            for c in nx.connected_components(
                sub.subgraph([p for p in nodes if sub.degree(p) > 2])
            )
        ]
        metrics = dict(
            mean_diameter_px=rnd(w.mean()),
            min_width_px=rnd(w.min()),
            max_width_px=rnd(w.max()),
            width_sd_px=rnd(w.std()),
            orientation_deg=rnd(np.degrees(np.arctan2(direction[1], direction[0]))),
            tortuosity=rnd(length / max(np.linalg.norm(direction), 1e-6)),
            mean_curvature_per_px=rnd(k.mean()),
            effective_radius_px=rnd(1 / k.mean()) if k.mean() > 1e-8 else None,
            branch_count=len(branches),
            graph_length_px=rnd(sub.size(weight="weight")),
            aspect_ratio=rnd(length / w.mean()),
        )
        paths.append(
            dict(
                side=(
                    "image left"
                    if curve[:, 0].mean() < mask.shape[1] / 2
                    else "image right"
                ),
                length=rnd(length),
                metrics=metrics,
                branches=branches,
                distances=distances,
                widths=w.round(2).tolist(),
                bezier_controls=bezier(curve),
                polyline=curve.round(2).tolist(),
            )
        )
    if not paths:
        raise ValueError("No measurable centerline. Review the canal outline.")
    symmetry = None
    if len(paths) == 2 and paths[0]["side"] != paths[1]["side"]:
        lengths = [p["length"] for p in paths]
        symmetry = rnd(min(lengths) / max(lengths)) if max(lengths) > 0 else None
    total = rnd(sum(p["metrics"]["graph_length_px"] for p in paths))
    result = dict(
        paths=paths,
        marks=marks,
        total_graph_length_px=total,
        length_symmetry_ratio=symmetry,
        area_px=int(np.count_nonzero(mask)),
        summary=f"{len(paths)} measurable components, {total} px total skeleton length. Verify continuity, endpoints and laterality. Projected dimensions only.",
    )
    return result, mask, sk.astype("uint8") * 255
