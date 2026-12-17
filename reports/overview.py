"""Study-specific report sheet. All positions are on a fixed 1600 × 1120 canvas."""

import io
from pathlib import Path
from functools import lru_cache
import cv2
import numpy as np
import reportlab
from PIL import Image, ImageDraw, ImageFont, ImageOps

NAVY = "#071937"
BLUE = "#164fb0"
GREEN = "#067453"
INK = "#142842"
MUTED = "#475e77"
AMBER = "#92440e"
SIDES = ("image left", "image right")


def side_label(r, side):
    orientation = r.get("orientation")
    if orientation not in ("left", "right"):
        return side.capitalize()
    left = (side == SIDES[0]) == (orientation == "left")
    return "Patient left" if left else "Patient right"


def tooth_label(r, side):
    label = side_label(r, side)
    return {"Patient left": "Tooth 38", "Patient right": "Tooth 48"}.get(
        label, "Wisdom tooth"
    )


def distance(r, gap):
    if not gap:
        return "No candidate" if r.get("wisdom_model") else "Outline needed"
    if gap["distance_px"] is None:
        return "Trace needed"
    if gap["distance_px"] == 0:
        return "0 · Overlap"
    scale = r.get("mm_per_px")
    return (
        f"{gap['distance_px'] * scale:.2f} mm"
        if scale
        else f"{gap['distance_px']:.2f} px"
    )


def draw_teeth(canvas, r, distances=True):
    h, w = canvas.shape[:2]
    pen = max(1, round(w / 550))
    red, blue = (42, 40, 213, 255), (214, 81, 12, 255)

    def tag(label, x, y, color):
        font = cv2.FONT_HERSHEY_SIMPLEX
        scale = w / 1440
        weight = max(1, round(w / 920))
        (tw, th), baseline = cv2.getTextSize(label, font, scale, weight)
        pad = 2 * pen
        x = max(pad, min(w - tw - pad - 1, x - tw // 2))
        y = max(th + pad, min(h - baseline - pad - 1, y))
        cv2.rectangle(
            canvas, (x - pad, y - th - pad), (x + tw + pad, y + baseline), color, -1
        )
        cv2.putText(
            canvas,
            label,
            (x, y),
            font,
            scale,
            (255, 255, 255, 255),
            weight,
            cv2.LINE_AA,
        )

    for g in r.get("wisdom", []):
        poly = np.int32(g["outline"])
        x, y, bw, bh = cv2.boundingRect(poly)
        cv2.rectangle(canvas, (x, y), (x + bw - 1, y + bh - 1), red, pen)
        cv2.polylines(canvas, [poly], True, red, max(1, pen // 2))
        tag(tooth_label(r, g["side"]), x + bw // 2, y - 5 * pen, red)
        if distances and g["segment"]:
            a, b = map(tuple, g["segment"])
            pos = (
                (
                    max(w // 14, x - w // 11)
                    if x < w // 2
                    else min(w - w // 14, x + bw + w // 11)
                ),
                max(h // 10, y - h // 8),
            )
            cv2.line(canvas, a, pos, blue, max(1, pen // 2))
            cv2.line(canvas, a, b, blue, pen + 1)
            for pt in (a, b):
                cv2.circle(canvas, pt, pen * 2, blue, -1)
            tag(distance(r, g).replace("0 · Overlap", "Overlap"), *pos, blue)


def metrics(r, mask):
    """Summarize each image half. Keep ambiguous multi-path metrics unavailable."""
    scale = r.get("mm_per_px") or 1
    unit = "mm" if r.get("mm_per_px") else "px"
    mid = mask.shape[1] // 2
    rows = []
    for i, side in enumerate(SIDES):
        paths = [p for p in r["paths"] if p["side"] == side]
        half = mask[:, mid:] if i else mask[:, :mid]
        contours, _ = cv2.findContours(half, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
        p = paths[0] if len(paths) == 1 else None
        m = p["metrics"] if p else {}
        rows.append(
            dict(
                side=side,
                label=side_label(r, side),
                unit=unit,
                paths=len(paths),
                length=p["length"] * scale if p else None,
                area=cv2.countNonZero(half) * scale**2 if contours else None,
                perimeter=(
                    sum(cv2.arcLength(c, True) for c in contours) * scale
                    if contours
                    else None
                ),
                mean_width=m["mean_diameter_px"] * scale if p else None,
                min_width=m["min_width_px"] * scale if p else None,
                max_width=m["max_width_px"] * scale if p else None,
                tortuosity=m.get("tortuosity"),
                curvature=m["mean_curvature_per_px"] / scale if p else None,
            )
        )
    return rows


@lru_cache(maxsize=48)
def font(size, bold):
    file = "VeraBd.ttf" if bold else "Vera.ttf"
    return ImageFont.truetype(
        str(Path(reportlab.__file__).parent / "fonts" / file), size
    )


def overview(im, annotated, imgs, r, code, date):
    page = Image.new("RGB", (1600, 1120), "#edf2f8")
    draw = ImageDraw.Draw(page)

    def box(x, y, w, h, color):
        draw.rectangle((x, y, x + w - 1, y + h - 1), fill=color)

    def text(x, y, label, size=18, color=INK, bold=False, anchor="lm", limit=None):
        label = str(label)
        while (
            limit
            and size > 10
            and draw.textlength(label, font=font(size, bold)) > limit
        ):
            size -= 1
        draw.text((x, y), label, font=font(size, bold), fill=color, anchor=anchor)

    def panel(x, y, w, h, title):
        draw.rounded_rectangle(
            (x, y, x + w - 1, y + h - 1),
            radius=9,
            fill="white",
            outline="#c3cfde",
            width=2,
        )
        draw.rounded_rectangle((x, y, x + w - 1, y + 34), radius=8, fill=NAVY)
        box(x, y + 22, w, 13, NAVY)
        text(x + w // 2, y + 18, title.upper(), 16, "white", True, "mm", w - 12)

    def picture(image, x, y, w, h):
        box(x, y, w, h, "#060e1a")
        view = ImageOps.contain(image, (w, h), Image.Resampling.LANCZOS)
        page.paste(view, (x + (w - view.width) // 2, y + (h - view.height) // 2))

    box(0, 0, 1600, 93, NAVY)
    text(
        26,
        32,
        "AI-Assisted Dental Nerve Mapping and Morphological Analysis",
        34,
        "white",
        True,
    )
    text(
        27,
        69,
        "Mandibular canal mapping   /   Lower third molars   /   Projected distance measurement",
        20,
        "#acdaff",
    )
    text(1570, 36, "NeuroDent", 32, "white", True, "rm")
    text(1570, 70, "RESEARCH REPORT", 16, "#acdaff", True, "rm")
    box(0, 93, 1600, 70, "white")
    for x, title, value, width in [
        (26, "STUDY CODE", code, 330),
        (390, "MODALITY", "Panoramic X-ray", 230),
        (668, "UPLOADED", date[:10], 170),
        (897, "IMAGE SIZE", f"{im.shape[1]} × {im.shape[0]} px", 230),
        (1170, "CANAL SOURCE", r["source"], 398),
    ]:
        text(x, 113, title, 14, MUTED, True)
        text(x, 139, value, 20, NAVY, True, limit=width)
    panel(16, 176, 1080, 485, "Annotated panoramic X-ray")
    picture(Image.open(io.BytesIO(annotated)), 18, 211, 1076, 408)
    for x, color, label in [
        (39, GREEN, "Canal mask"),
        (282, "#d7a500", "Centerline"),
        (525, "#cf2932", "Wisdom tooth"),
        (799, BLUE, "Projected gap"),
    ]:
        box(x, 637, 28, 6, color)
        text(x + 39, 640, label, 17, INK, True)
    gaps = {g["side"]: g for g in r["wisdom"]}
    base = cv2.resize(
        im,
        (560, max(1, round(560 * im.shape[0] / im.shape[1]))),
        interpolation=cv2.INTER_AREA,
    )
    for i, (key, title) in enumerate(
        [
            ("mask", "Canal segmentation"),
            ("teeth", "Wisdom tooth outlines"),
            ("path", "Canal centerlines"),
        ]
    ):
        x = 16 + i * 364
        panel(x, 673, 352, 183, title)
        if key == "teeth":
            layer = np.zeros((*base.shape, 4), np.uint8)
            items = [
                dict(
                    g,
                    outline=np.rint(
                        np.array(g["outline"])
                        * [base.shape[1] / im.shape[1], base.shape[0] / im.shape[0]]
                    ).tolist(),
                )
                for g in gaps.values()
            ]
            draw_teeth(layer, dict(r, wisdom=items), False)
        else:
            layer = cv2.resize(
                cv2.imdecode(np.frombuffer(imgs[key], np.uint8), -1),
                base.shape[::-1],
                interpolation=cv2.INTER_AREA,
            )
        rgb = cv2.cvtColor(base, cv2.COLOR_GRAY2RGB)
        if key == "mask":
            rgb[layer > 35] = [12, 216, 105]
        elif key == "path":
            rgb[layer[:, :, 3] > 12] = [255, 219, 28]
        else:
            rgb[layer[:, :, 3] > 0] = layer[layer[:, :, 3] > 0, :3][:, ::-1]
        picture(Image.fromarray(rgb), x + 2, 708, 348, 146)
        if key == "teeth" and not gaps:
            box(x + 49, 766, 254, 32, NAVY)
            text(
                x + 176,
                782,
                (
                    "No accepted candidates"
                    if r.get("wisdom_model")
                    else "Awaiting tooth outlines"
                ),
                16,
                "white",
                True,
                "mm",
            )
    rows = r["bilateral"]
    unit = rows[0]["unit"]
    panel(16, 868, 1080, 200, "Morphological analysis   /   2D projection")
    for i, (label, k, u) in enumerate(
        [
            ("Canal length", "length", unit),
            ("Mean width", "mean_width", unit),
            ("Mask area", "area", unit + "²"),
            ("Perimeter", "perimeter", unit),
            ("Minimum width", "min_width", unit),
            ("Maximum width", "max_width", unit),
            ("Tortuosity", "tortuosity", ""),
            ("Mean curvature", "curvature", "1/" + unit),
        ]
    ):
        x = 19 + 539 * (i // 4)
        y = 957 + 30 * (i % 4)
        if i % 4 == 0:
            text(x + 15, 924, "Parameter", 16, MUTED, True)
            for j, row in enumerate(rows):
                text(x + 312 + 146 * j, 924, row["label"], 16, MUTED, True, "mm")
        if i % 2 == 0:
            box(x, y - 14, 535, 29, "#eff5fc")
        text(x + 15, y, label, 16)
        for j, row in enumerate(rows):
            val = row[k]
            text(
                x + 312 + 146 * j,
                y,
                ("—" if val is None else f"{val:.{4 if k=='curvature' else 2}f} {u}"),
                16,
                INK,
                True,
                "mm",
                140,
            )
    panel(1110, 176, 474, 284, "Result summary")
    for i, row in enumerate(rows):
        side = row["side"]
        for j in range(2):
            y = 242 + i * 60 + j * 120
            label = row["label"] + " · " + ("Canal" if not j else tooth_label(r, side))
            state = (
                (
                    "Traced"
                    if row["paths"] == 1
                    else "Review trace" if row["paths"] else "No trace"
                )
                if not j
                else (
                    gaps[side].get("source", "Manual")
                    if side in gaps
                    else ("Unconfirmed" if r.get("wisdom_model") else "Not outlined")
                )
            )
            text(1128, y, label, 17, INK, True, limit=274)
            text(
                1564,
                y,
                state,
                17,
                GREEN if state in ("Traced", "Manual", "Imported") else AMBER,
                True,
                "rm",
            )
            if y < 420:
                box(1126, y + 29, 438, 1, "#d7deeb")
    panel(1110, 472, 474, 189, "Distance measurement")
    for i, row in enumerate(rows):
        text(1128, 535 + i * 44, row["label"], 18, INK, True)
        text(
            1564, 535 + i * 44, distance(r, gaps.get(row["side"])), 20, BLUE, True, "rm"
        )
    text(1128, 628, "Image calibration", 16, MUTED)
    text(
        1564,
        628,
        f"{r['mm_per_px']:g} mm/px" if r.get("mm_per_px") else "Uncalibrated",
        17,
        INK,
        True,
        "rm",
    )
    timing = r.get("inference_seconds")
    title = (
        "Trace review"
        if timing is None
        else f"Trace review    /    Inference {timing:.2f} s"
    )
    panel(1110, 673, 474, 183, title)
    partial = r.get("possible_partial_trace") or any(t["paths"] != 1 for t in rows)
    text(
        1128,
        734,
        "Check trace coverage" if partial else "Verify both canal boundaries",
        21,
        AMBER,
        True,
    )
    text(1128, 768, "A short trace can overestimate the gap.", 17)
    if r["source"] == "AI OPG-region-a3243bb6fc":
        # Region localization only, measured on the held-out split in docs/region-model.md.
        text(1128, 804, "Region model test set · 20 scans", 16, MUTED, True)
        text(1128, 831, "Region Dice 0.826    /    Region IoU 0.711", 16)
    else:
        text(1128, 815, "Scores for this scan are not validated.", 17)
    panel(1110, 868, 474, 200, "Risk assessment and review")
    text(1128, 936, "Clinical risk undetermined", 22, NAVY, True)
    for i, t in enumerate(
        [
            "Confirm tooth identity and root outlines",
            "with a dental radiologist. 2D overlap",
            "cannot establish nerve contact.",
        ]
    ):
        text(1128, 977 + i * 29, t, 18)
    box(0, 1080, 1600, 40, NAVY)
    text(
        24,
        1100,
        "RESEARCH ONLY     /     The bony canal is a proxy for the nerve. Projected measurements cannot establish surgical clearance.",
        16,
        "white",
    )
    text(1570, 1100, "NeuroDent", 17, "white", True, "rm")
    buf = io.BytesIO()
    page.save(buf, format="PNG", compress_level=3)
    return buf.getvalue()
