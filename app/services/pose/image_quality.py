"""Basic image quality checks with OpenCV. Thresholds are preliminary."""
from dataclasses import dataclass, field

import cv2
import numpy as np

MIN_SIDE = 320
MAX_SIDE = 10000
BRIGHTNESS_MIN = 50
BRIGHTNESS_MAX = 215
BLUR_MIN = 30.0
ANALYSIS_MAX_SIDE = 1280


@dataclass
class QualityResult:
    ok: bool
    issues: list = field(default_factory=list)
    image: object = None  # BGR array (possibly downscaled) when readable


def check_quality(data):
    arr = np.frombuffer(data, np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        return QualityResult(False, ["The image could not be read. Try another file."])

    h, w = img.shape[:2]
    issues = []
    if min(h, w) < MIN_SIDE:
        issues.append(f"The image is too small (the shorter side must be at least {MIN_SIDE} pixels).")
    if max(h, w) > MAX_SIDE:
        issues.append("The image is too large. Use a smaller photo.")
        return QualityResult(False, issues)

    scale = ANALYSIS_MAX_SIDE / max(h, w)
    if scale < 1:
        img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    brightness = float(gray.mean())
    if brightness < BRIGHTNESS_MIN:
        issues.append("The image is too dark. Take the photo in better light.")
    elif brightness > BRIGHTNESS_MAX:
        issues.append("The image is too bright or overexposed. Avoid strong backlight.")

    if float(cv2.Laplacian(gray, cv2.CV_64F).var()) < BLUR_MIN:
        issues.append("The image looks blurry. Hold the camera steady and make sure it is in focus.")

    return QualityResult(not issues, issues, img)