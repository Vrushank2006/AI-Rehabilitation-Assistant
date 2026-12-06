from app.services.pose import geometry as g
from app.services.pose.rules.base import Criterion, Finding, trunk_points


def _body_line(lms):
    sp = g.side_points(lms, "shoulder", "hip", "knee")
    if not sp:
        return None
    shoulder, hip, knee = sp[1]
    ang = g.angle_at(shoulder, hip, knee)
    if ang is None:
        return None
    if ang >= 160:
        return Finding(True, f"Shoulders, hips and knees are close to a straight line (about {ang:.0f}°).")
    return Finding(
        False, f"Shoulder-hip-knee angle is about {ang:.0f}°.",
        "The hips do not look fully lifted into a straight line.",
        "Squeeze the buttocks and lift the hips until shoulders, hips and knees line up, without over-arching the back.")


def _knee_angle(lms):
    sp = g.side_points(lms, "hip", "knee", "ankle")
    if not sp:
        return None
    hip, knee, ankle = sp[1]
    ang = g.angle_at(hip, knee, ankle)
    if ang is None:
        return None
    if 70 <= ang <= 125:
        return Finding(True, f"Knees are bent at a suitable angle (about {ang:.0f}°).")
    return Finding(
        False, f"Knee angle is about {ang:.0f}°.",
        "The feet look too close to or too far from the hips.",
        "Place the feet flat on the floor, roughly hip-width apart, with the knees bent about 90 degrees.")


def _knee_spacing(lms):
    pts = g.get_points(lms, "left_hip", "right_hip", "left_knee", "right_knee")
    if not pts:
        return None
    lh, rh, lk, rk = pts
    hip_w = g.distance(lh, rh)
    if hip_w == 0:
        return None
    ratio = g.distance(lk, rk) / hip_w
    if 0.75 <= ratio <= 1.35:
        return Finding(True, "Knees are about as far apart as the hips.")
    return Finding(
        False, f"Knee spacing is about {ratio:.1f} times the hip width.",
        "The knees appear to fall inward or outward.",
        "Keep the knees in line with the hips and feet throughout the lift.")


def _back_flat(lms):
    tp = trunk_points(lms)
    if tp is None:
        return None
    ang = g.angle_from_horizontal(*tp)
    if ang is None:
        return None
    if ang <= 15:
        return Finding(True, f"Back is close to level (about {ang:.0f}° from horizontal).")
    return Finding(
        False, f"Back is about {ang:.0f}° from horizontal.",
        "The back does not look level; it may be sagging or arching.",
        "Tighten the abdominal muscles and keep the back flat like a table.")


def _leg_in_line(lms):
    best = None
    for side in ("left", "right"):
        pts = g.get_points(lms, f"{side}_shoulder", f"{side}_hip", f"{side}_ankle")
        if pts is None:
            continue
        shoulder, hip, ankle = pts
        reach = abs(ankle[0] - hip[0])
        if best is None or reach > best[0]:
            best = (reach, g.angle_at(shoulder, hip, ankle))
    if best is None or best[1] is None:
        return None
    ang = best[1]
    if ang >= 160:
        return Finding(True, f"Extended leg is in line with the trunk (about {ang:.0f}°).")
    return Finding(
        False, f"Leg-to-trunk angle is about {ang:.0f}°.",
        "The extended leg does not look in line with the trunk.",
        "Extend the leg straight back, level with the trunk, without lifting it higher.")


def _arm_in_line(lms):
    best = None
    for side in ("left", "right"):
        pts = g.get_points(lms, f"{side}_hip", f"{side}_shoulder", f"{side}_wrist")
        if pts is None:
            continue
        hip, shoulder, wrist = pts
        reach = abs(wrist[0] - shoulder[0])
        if best is None or reach > best[0]:
            best = (reach, g.angle_at(hip, shoulder, wrist))
    if best is None or best[1] is None:
        return None
    ang = best[1]
    if ang >= 150:
        return Finding(True, f"Extended arm is in line with the trunk (about {ang:.0f}°).")
    return Finding(
        False, f"Arm-to-trunk angle is about {ang:.0f}°.",
        "The extended arm does not look in line with the trunk.",
        "Reach the arm straight forward, level with the trunk.")


def _hips_level(lms):
    pts = g.get_points(lms, "left_hip", "right_hip")
    if not pts:
        return None
    lh, rh = pts
    width = g.distance(lh, rh)
    if width == 0:
        return None
    diff = abs(lh[1] - rh[1]) / width
    if diff <= 0.15:
        return Finding(True, "Hips are level.")
    return Finding(
        False, f"Hip heights differ by about {diff * 100:.0f}% of hip width.",
        "The hips look tilted or rotated.",
        "Keep both hips square to the floor as the limbs extend.")


RULES = {
    "back_glute_bridge": [
        Criterion("body_line", "Shoulder-hip-knee line", ("side",), 4, _body_line),
        Criterion("knee_angle", "Knee bend", ("side",), 2, _knee_angle),
        Criterion("knee_spacing", "Knee alignment", ("front",), 2, _knee_spacing),
    ],
    "back_bird_dog": [
        Criterion("back_flat", "Back position", ("side",), 3, _back_flat),
        Criterion("leg_in_line", "Extended leg", ("side",), 3, _leg_in_line),
        Criterion("arm_in_line", "Extended arm", ("side",), 2, _arm_in_line),
        Criterion("hips_level", "Hip level", ("front", "back"), 2, _hips_level),
    ],
}