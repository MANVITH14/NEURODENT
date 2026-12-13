import cv2
import numpy as np


def region_input(im: np.ndarray) -> np.ndarray:
    """Reduce scanner-specific brightness differences before bilateral inference."""
    gray = cv2.resize(im, (320, 160), interpolation=cv2.INTER_AREA)
    gray = cv2.createCLAHE(2.0, (8, 4)).apply(gray)
    gray = gray.astype(np.float32)
    gray = (gray - gray.mean()) / max(15, gray.std())
    return np.stack([gray[:, :160], gray[:, 160:][:, ::-1]])[:, None]
