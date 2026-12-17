import csv, io, json
import cv2, numpy as np
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas
from utils.image import png
from reports.overview import draw_teeth, overview


def layers(im: np.ndarray, mask: np.ndarray, sk: np.ndarray, r: dict) -> dict:
    """Encode each layer before reusing the same full-resolution RGBA buffer."""
    h, w = im.shape
    result = {"mask": png(mask), "skeleton": png(sk)}
    canvas = np.zeros((h, w, 4), np.uint8)
    draw_marks(canvas, r, w)
    result["landmarks"] = png(canvas)
    canvas.fill(0)
    draw_paths(canvas, r, w)
    result["path"] = png(canvas)
    canvas.fill(0)
    canvas[mask > 0] = (66, 185, 9, 137)
    draw_paths(canvas, r, w)
    draw_marks(canvas, r, w)
    draw_teeth(canvas, r)
    result["overlay"] = png(canvas)
    if r.get("regions"):
        canvas.fill(0)
        for item in r["regions"]:
            edge = np.int32(item["boundary"])
            cv2.fillPoly(canvas, [edge], (32, 180, 255, 55))
            cv2.polylines(canvas, [edge], True, (32, 180, 255, 255), max(2, w // 600))
        result["regions"] = png(canvas)
    return result


def draw_marks(marks: np.ndarray, r: dict, w: int) -> None:
    for i, m in enumerate(r["marks"], 1):
        p = tuple(map(int, m["xy"]))
        cv2.circle(marks, p, max(3, w // 160), (20, 198, 255, 255), -1)
        cv2.putText(
            marks,
            str(i),
            (p[0] + 6, p[1] - 5),
            0,
            max(0.45, w / 2400),
            (20, 198, 255, 255),
            2,
        )


def draw_paths(paths: np.ndarray, r: dict, w: int) -> None:
    for path in r["paths"]:
        points = np.int32(path["polyline"])
        step = max(4, w // 112)
        for i in range(0, len(points), step):
            cv2.polylines(
                paths,
                [points[i : i + max(3, step * 2 // 3)]],
                False,
                (21, 221, 255, 255),
                max(2, w // 520),
            )


def composite(im: np.ndarray, data: bytes) -> np.ndarray:
    """Blend in strips to bound temporary allocations for large scans."""
    layer = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_UNCHANGED)
    image = cv2.cvtColor(im, cv2.COLOR_GRAY2BGR)
    for start in range(0, len(im), 64):
        stripe = layer[start : start + 64]
        dest = image[start : start + 64]
        visible = stripe[:, :, 3] > 0
        alpha = stripe[visible, 3:4].astype(np.float32) / 255
        dest[visible] = (
            dest[visible] * (1 - alpha) + stripe[visible, :3] * alpha
        ).astype(np.uint8)
    return image


def exports(im: np.ndarray, imgs: dict, r: dict, code: str, date: str) -> dict:
    csvfile = io.StringIO()
    writer = csv.writer(csvfile)
    gaps = {t["side"]: t for t in r.get("wisdom", [])}
    writer.writerow(
        [
            "path",
            "side",
            "length_px",
            *r["paths"][0]["metrics"],
            "source",
            "method",
            "warning",
            "same_side_wisdom_to_canal_2d_px",
            "wisdom_projection_status",
            "user_mm_per_px",
            "projected_gap_mm",
            "tooth_source",
            "tooth_model",
        ]
    )
    for i, p in enumerate(r["paths"], 1):
        writer.writerow(
            [
                i,
                p["side"],
                p["length"],
                *p["metrics"].values(),
                r["source"],
                r.get("method", ""),
                r.get("warning", ""),
                gaps.get(p["side"], {}).get("distance_px"),
                gaps.get(p["side"], {}).get("status"),
                r.get("mm_per_px"),
                gaps.get(p["side"], {}).get("distance_mm"),
                gaps.get(p["side"], {}).get(
                    "source", "Manual" if p["side"] in gaps else ""
                ),
                gaps.get(p["side"], {}).get("tooth_model"),
            ]
        )
    stream = io.BytesIO()
    doc = Canvas(stream, pagesize=(595, 842))

    def line(y, t, size=10, bold=False):
        doc.setFillColorRGB(0.06, 0.19, 0.38)
        doc.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        doc.drawString(38, y, t)

    def header(title):
        line(790, "NeuroDent   /   " + title, 18, True)
        line(
            765,
            f"Patient code   {code}      |      Study date   {date}      |      {r['source']}",
        )
        line(
            28,
            "RESEARCH ONLY    /    Unvalidated 2D projections. Do not use for diagnosis or surgical planning.",
            9,
            True,
        )

    annotated = png(composite(im, imgs["overlay"]))
    sheet = overview(im, annotated, imgs, r, code, date)
    doc.setPageSize((960, 672))
    doc.drawImage(ImageReader(io.BytesIO(sheet)), 0, 0, 960, 672)
    doc.showPage()
    doc.setPageSize((595, 842))
    header("Panoramic canal analysis")
    for i, name in enumerate(
        [
            "original",
            "regions" if r.get("regions") else "landmarks",
            "mask",
            "path",
        ]
    ):
        if name == "original":
            image = im
        elif name == "mask":
            image = cv2.imdecode(np.frombuffer(imgs[name], np.uint8), 0)
        else:
            image = composite(im, imgs[name])
        if i < 4:
            scale = min(1, 1100 / im.shape[1])
            data = png(
                cv2.resize(
                    image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA
                )
            )
            x = 38 + 264 * (i % 2)
            y = 574 - 170 * (i // 2)
            doc.drawImage(
                ImageReader(io.BytesIO(data)), x, y, 250, 130, preserveAspectRatio=True
            )
            doc.drawString(x, y + 138, name.capitalize())
        del image
    line(368, "Research summary", 14, True)
    line(343, r["summary"], 9)
    line(
        320,
        f"Area {r['area_px']} px²   |   Bilateral length ratio {r['length_symmetry_ratio'] or 'unavailable'}",
    )
    line(284, "Review indicators", 14, True)
    line(
        260,
        (
            "Check fragmented or joined canals."
            if len(r["paths"]) != 2 or r.get("possible_partial_trace")
            else "Confirm that both components represent canals."
        ),
    )
    line(
        240,
        (
            "Landmark confidence requires independent calibration."
            if r["marks"]
            else "No landmarks supplied or detected."
        ),
    )
    line(
        220,
        "Verify canal boundaries and image magnification with a qualified dental radiologist.",
    )
    line(
        200,
        "The bony canal is a proxy for the nerve. No clinical risk category is inferred.",
    )
    if r.get("experimental"):
        line(
            178,
            "Experimental AI localization. Path and width are image-based estimates, without expert validation.",
            9,
            True,
        )
        for i, item in enumerate(r["regions"]):
            line(
                155 - 18 * i,
                f"{item['side']}    Region score {item['region_score']:.2f}    Contrast support {item['contrast_support']:.0%}",
            )
        line(
            104,
            "Region scores are uncalibrated. Missing traces do not establish anatomical absence.",
        )
    if "mean_probability" in r:
        line(
            178, f"Mean foreground probability before closing   {r['mean_probability']}"
        )
    doc.showPage()
    if gaps:
        header("Lower wisdom teeth and mandibular canal")
        preview = cv2.imdecode(np.frombuffer(annotated, np.uint8), 1)
        scale = min(1, 1500 / im.shape[1])
        preview = cv2.resize(
            preview, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA
        )
        doc.drawImage(
            ImageReader(io.BytesIO(png(preview))),
            38,
            413,
            518,
            305,
            preserveAspectRatio=True,
        )
        line(
            395,
            "Red   Tooth outline       Blue   Shortest projected gap or overlap point",
            10,
        )
        for i, (side, item) in enumerate(sorted(gaps.items())):
            distance = item["distance_px"]
            label = (
                "No traced canal on this side"
                if distance is None
                else f"{distance:.2f} px"
            )
            if distance == 0:
                label += "   Projected overlap"
            line(
                345 - i * 26,
                f"{side.capitalize()}    /    {label}    /    {item.get('source','Manual')}",
                12,
                True,
            )
        line(
            253,
            "Minimum distance between the outlined tooth and same-side canal mask in the 2D image.",
        )
        line(
            230,
            "Check the full root outline and canal coverage. Partial traces can overestimate separation.",
        )
        line(
            207,
            "Projected overlap cannot establish contact. Actual nerve clearance cannot be inferred.",
        )
        doc.showPage()
    header("Measurements and landmarks")
    lines = []
    for i, m in enumerate(r["marks"], 1):
        lines.append(
            f"{i}. {m['name']}   {m['xy']}    Confidence {m.get('confidence','manual')}"
        )
    for i, p in enumerate(r["paths"], 1):
        lines.append(f"Path {i}   /   {p['side']}   /   Centerline {p['length']} px")
        lines.extend(f"   {k.replace('_',' ')}   {v}" for k, v in p["metrics"].items())
        lines.extend(
            f"   {d['name']} to path   {d['distance_px']} px" for d in p["distances"]
        )
    for i, t in enumerate(lines):
        if i and not i % 34:
            doc.showPage()
            header("Measurements continued")
        line(722 - 19 * (i % 34), t, bold=t.startswith("Path"))
    doc.save()
    return dict(
        pdf=stream.getvalue(),
        csv=csvfile.getvalue().encode(),
        json=json.dumps(dict(patient_code=code, date=date, **r)).encode(),
        annotated=annotated,
        report=sheet,
    )
