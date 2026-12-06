"""Geometry helpers. Landmarks are dicts: name -> (x_pixels, y_pixels, visibility)."""
import numpy as np

MIN_VISIBILITY = 0.5


def angle_at(a, b, c):
    """Angle in degrees at point b formed by a-b-c (None if degenerate)."""
    ba = np.asarray(a, float) - np.asarray(b, float)
    bc = np.asarray(c, float) - np.asarray(b, float)
    n1, n2 = np.linalg.norm(ba), np.linalg.norm(bc)
    if n1 == 0 or n2 == 0:
        return None
    cos = np.clip(np.dot(ba, bc) / (n1 * n2), -1.0, 1.0)
    return float(np.degrees(np.arccos(cos)))


def angle_from_vertical(top, bottom):
    v = np.asarray(bottom, float) - np.asarray(top, float)
    n = np.linalg.norm(v)
    if n == 0:
        return None
    return float(np.degrees(np.arccos(np.clip(abs(v[1]) / n, 0, 1))))


def angle_from_horizontal(p1, p2):
    v = np.asarray(p2, float) - np.asarray(p1, float)
    n = np.linalg.norm(v)
    if n == 0:
        return None
    return float(np.degrees(np.arccos(np.clip(abs(v[0]) / n, 0, 1))))


def distance(a, b):
    return float(np.linalg.norm(np.asarray(a, float) - np.asarray(b, float)))


def midpoint(a, b):
    return (np.asarray(a, float) + np.asarray(b, float)) / 2


def get_points(lms, *names):
    """Return [point, ...] if every landmark is visible enough, else None."""
    points = []
    for name in names:
        lm = lms.get(name)
        if lm is None or lm[2] < MIN_VISIBILITY:
            return None
        points.append(np.array(lm[:2], dtype=float))
    return points


def side_points(lms, *parts):
    """Points for the better-visible body side: returns (side, [points]) or None."""
    best = None
    for side in ("left", "right"):
        names = [f"{side}_{p}" for p in parts]
        pts = get_points(lms, *names)
        if pts is None:
            continue
        score = sum(lms[n][2] for n in names)
        if best is None or score > best[0]:
            best = (score, side, pts)
    return None if best is None else (best[1], best[2])