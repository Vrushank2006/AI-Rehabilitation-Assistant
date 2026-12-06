"""Shared rule building blocks. All thresholds are PRELIMINARY and must be
reviewed by a qualified physiotherapist before any real-world use."""
from dataclasses import dataclass
from typing import Callable, Optional, Tuple

from app.services.pose import geometry as g

VIEW_ORDER = ("front", "side", "back", "angle45")
VIEW_LABELS = {"front": "Front view", "side": "Side view",
               "back": "Back view", "angle45": "45-degree view"}


@dataclass(frozen=True)
class Finding:
    passed: bool
    observation: str
    mistake: Optional[str] = None
    correction: Optional[str] = None


@dataclass(frozen=True)
class Criterion:
    key: str
    label: str
    views: Tuple[str, ...]
    weight: int
    check: Callable  # (landmarks) -> Finding or None when it cannot be assessed


def trunk_points(lms):
    """(mid-shoulder, mid-hip), using both sides if possible, else the best side."""
    pts = g.get_points(lms, "left_shoulder", "right_shoulder", "left_hip", "right_hip")
    if pts:
        ls, rs, lh, rh = pts
        return g.midpoint(ls, rs), g.midpoint(lh, rh)
    sp = g.side_points(lms, "shoulder", "hip")
    if sp:
        shoulder, hip = sp[1]
        return shoulder, hip
    return None


def trunk_upright(max_deg, label):
    def check(lms):
        tp = trunk_points(lms)
        if tp is None:
            return None
        lean = g.angle_from_vertical(*tp)
        if lean is None:
            return None
        if lean <= max_deg:
            return Finding(True, f"Trunk is close to upright (about {lean:.0f}° from vertical).")
        return Finding(
            False, f"Trunk is tilted about {lean:.0f}° from vertical.",
            f"The trunk appears to lean more than expected ({label}).",
            "Keep the trunk tall and avoid leaning to help the movement.")
    return check


def raised_arm(lms):
    """The arm with the largest elevation: (elevation_deg, shoulder, elbow, wrist) or None."""
    best = None
    for side in ("left", "right"):
        pts = g.get_points(lms, f"{side}_hip", f"{side}_shoulder", f"{side}_elbow", f"{side}_wrist")
        if pts is None:
            continue
        hip, shoulder, elbow, wrist = pts
        elevation = g.angle_at(hip, shoulder, wrist)
        if elevation is not None and (best is None or elevation > best[0]):
            best = (elevation, shoulder, elbow, wrist)
    return best