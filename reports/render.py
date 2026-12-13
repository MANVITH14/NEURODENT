import csv, io, json
import cv2, numpy as np
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas
from utils.image import png


def layers(im: np.ndarray, mask: np.ndarray, sk: np.ndarray, r: dict) -> dict:
    h, w = im.shape
    marks = np.zeros((h, w, 4), np.uint8)
    paths = marks.copy()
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
    for path in r["paths"]:
        cv2.polylines(
            paths,
            [np.int32(path["polyline"])],
            False,
            (0, 255, 140, 255),
            max(2, w // 550),
        )
    overlay = np.zeros_like(paths)
    overlay[mask > 0] = (255, 130, 12, 140)
    for a in (paths, marks):
        overlay[a[:, :, 3] > 0] = a[a[:, :, 3] > 0]
    result = dict(mask=mask, skeleton=sk, path=paths, landmarks=marks, overlay=overlay)
    if r.get("regions"):
        regions = np.zeros_like(paths)
        for item in r["regions"]:
            edge = np.int32(item["boundary"])
            cv2.fillPoly(regions, [edge], (32, 180, 255, 55))
            cv2.polylines(regions, [edge], True, (32, 180, 255, 255), max(2, w // 600))
        result["regions"] = regions
    return result


def exports(im: np.ndarray, imgs: dict, r: dict, code: str, date: str) -> dict:
    csvfile = io.StringIO()
    writer = csv.writer(csvfile)
    writer.writerow(
        [
            "path",
            "side",
            "length_px",
            *r["paths"][0]["metrics"],
            "source",
            "method",
            "warning",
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

    header("Panoramic canal analysis")
    originals = {}
    base = cv2.cvtColor(im, cv2.COLOR_GRAY2BGR)
    for i, name in enumerate(
        [
            "original",
            "regions" if r.get("regions") else "landmarks",
            "mask",
            "path",
            "overlay",
        ]
    ):
        if name == "original":
            image = im
        elif name == "mask":
            image = imgs[name]
        else:
            layer = imgs[name]
            image = base.copy()
            visible = layer[:, :, 3] > 0
            alpha = layer[visible, 3:4].astype(np.float32) / 255
            image[visible] = (
                base[visible] * (1 - alpha) + layer[visible, :3] * alpha
            ).astype(np.uint8)
        if name == "overlay":
            originals[name] = png(image)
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
        annotated=originals["overlay"],
    )
