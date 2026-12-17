"""Mirrored posterior patches in OPG image coordinates."""

import cv2
import numpy as np

SIZE = 96


def patches(im):
    h, w = im.shape
    y0, y1 = round(h * 0.26), round(h * 0.90)
    x0, x1 = round(w * 0.06), round(w * 0.38)
    for right in (False, True):
        crop = (im[:, ::-1] if right else im)[y0:y1, x0:x1]
        gray = cv2.resize(crop, (SIZE, SIZE), interpolation=cv2.INTER_AREA)
        gray = cv2.createCLAHE(2.0, (4, 4)).apply(gray).astype(np.float32)
        gray = (gray - gray.mean()) / max(gray.std(), 12.0)
        yield gray, np.array([x0, y0]), np.array([x1 - x0, y1 - y0]) / SIZE, right
