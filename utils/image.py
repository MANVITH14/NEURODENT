import io, json
from pathlib import Path
import cv2
import numpy as np
from PIL import Image
import pydicom
from pydicom.pixels import apply_modality_lut, apply_voi_lut

CFG = json.loads(Path("configs/data.json").read_text())
LIMIT = 18000000


def decode(raw: bytes, ext: str) -> np.ndarray:
    if ext.lower() in (".dcm", ".dicom"):
        ds = pydicom.dcmread(io.BytesIO(raw))
        if (
            ds.Rows * ds.Columns > LIMIT
            or ds.SamplesPerPixel != 1
            or int(ds.get("NumberOfFrames", 1)) != 1
        ):
            raise ValueError("Unsupported DICOM")
        im = apply_voi_lut(apply_modality_lut(ds.pixel_array, ds), ds)
        if ds.PhotometricInterpretation == "MONOCHROME1":
            im = im.max() - im
    else:
        with Image.open(io.BytesIO(raw), formats=["PNG", "JPEG", "TIFF"]) as img:
            if img.width * img.height > LIMIT or getattr(img, "n_frames", 1) != 1:
                raise ValueError("Image too large")
            im = np.array(img if img.mode.startswith("I") else img.convert("L"))
    if im.dtype != np.uint8:
        im = cv2.normalize(im, None, 0, 255, cv2.NORM_MINMAX, cv2.CV_8U)
    return im


def png(im: np.ndarray) -> bytes:
    return cv2.imencode(".png", im)[1].tobytes()


def preprocess(im: np.ndarray, cfg: dict) -> np.ndarray:
    if "roi" in cfg:
        x, y, w, h = cfg["roi"]
        canvas = np.zeros_like(im)
        canvas[y : y + h, x : x + w] = im[y : y + h, x : x + w]
        im = canvas
    if cfg.get("denoise"):
        im = cv2.fastNlMeansDenoising(im)
    if k := cfg.get("median"):
        im = cv2.medianBlur(im, k)
    if k := cfg.get("gaussian"):
        im = cv2.GaussianBlur(im, (k, k), 0)
    if cfg.get("equalize"):
        im = cv2.equalizeHist(im)
    if cfg.get("clahe"):
        im = cv2.createCLAHE(2, (8, 8)).apply(im)
    return cv2.convertScaleAbs(im, alpha=cfg.get("contrast", 1.0))
