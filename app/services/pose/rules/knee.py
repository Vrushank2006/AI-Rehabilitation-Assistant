from app.services.pose import geometry as g
from app.services.pose.rules.base import Criterion, Finding, trunk_upright


def _knee_extension(lms):
    sp = g.side_points(lms, "hip", "knee", "ankle")
    if not sp:
        return None
    hip, knee, ankle = sp[1]
    ang = g.angle_at(hip, knee, ankle)
    if ang is None:
        return None
    if ang >= 150:
        return Finding(True, f"Knee is close to straight (about {ang:.0f}°).")
    return Finding(
        False, f"Knee angle is about {ang:.0f}°.",
        "The knee does not look fully straightened at the end of the movement.",
        "Slowly straighten the knee until the leg is almost level, without forcing or locking it.")


def _knee_depth(lms):
    sp = g.side_points(lms, "hip", "knee", "ankle")
    if not sp:
        return None
    hip, knee, ankle = sp[1]
    ang = g.angle_at(hip, knee, ankle)
    if ang is None:
        return None
    if 100 <= ang <= 165:
        return Finding(True, f"Knee bend is shallow and controlled (about {ang:.0f}°).")
    if ang < 100:
        return Finding(
            False, f"Knee angle is about {ang:.0f}°.",
            "The squat looks deeper than a shallow, partial squat.",
            "Keep the squat shallow, roughly a quarter of the way down, unless advised otherwise.")
    return Finding(
        False, f"Knee angle is about {ang:.0f}°.",
        "The knees look almost straight, so the squat has barely started.",
        "Push the hips back and bend the knees a little further, staying comfortable.")


def _knee_over_toes(lms):
    sp = g.side_points(lms, "knee", "ankle", "heel", "foot_index")
    if not sp:
        return None
    knee, ankle, heel, toe = sp[1]
    direction = 1 if toe[0] > heel[0] else -1 if toe[0] < heel[0] else 0
    shank = g.distance(knee, ankle)
    if direction == 0 or shank == 0:
        return None
    excess = (knee[0] - toe[0]) * direction / shank
    if excess <= 0.05:
        return Finding(True, "Knee stays behind or in line with the toes.")
    return Finding(
        False, "Knee travels past the toes.",
        "The knee appears to move forward beyond the toes.",
        "Push the hips back as if sitting into a chair so the knees stay over the feet.")


def _knee_alignment(lms):
    hips = g.get_points(lms, "left_hip", "right_hip")
    if not hips:
        return None
    mid_x = (hips[0][0] + hips[1][0]) / 2
    worst = None
    for side in ("left", "right"):
        pts = g.get_points(lms, f"{side}_hip", f"{side}_knee", f"{side}_ankle")
        if pts is None:
            continue
        hip, knee, ankle = pts
        leg = g.distance(hip, ankle)
        if leg == 0 or ankle[1] == hip[1]:
            continue
        line_x = hip[0] + (ankle[0] - hip[0]) * (knee[1] - hip[1]) / (ankle[1] - hip[1])
        inward = 1 if mid_x > hip[0] else -1
        deviation = (knee[0] - line_x) * inward / leg
        worst = deviation if worst is None else max(worst, deviation)
    if worst is None:
        return None
    if worst <= 0.06:
        return Finding(True, "Knees line up with the hips and ankles.")
    return Finding(
        False, "One or both knees drift inward of the hip-to-ankle line.",
        "The knees appear to collapse inward.",
        "Gently press the knees outward so they track in line with the second toe.")


KNEE_SIDE = ("side",)
RULES = {
    "knee_seated_extension": [
        Criterion("knee_extension", "Knee straightening", KNEE_SIDE, 3, _knee_extension),
        Criterion("trunk_upright", "Trunk position", KNEE_SIDE, 2,
                  trunk_upright(15, "leaning back can substitute for knee movement")),
    ],
    "knee_partial_squat": [
        Criterion("knee_depth", "Squat depth (knee bend)", KNEE_SIDE, 3, _knee_depth),
        Criterion("trunk_lean", "Trunk lean", KNEE_SIDE, 2,
                  trunk_upright(50, "some forward lean from the hips is normal in a squat")),
        Criterion("knee_over_toes", "Knee position over the toes", KNEE_SIDE, 2, _knee_over_toes),
        Criterion("knee_alignment", "Knee alignment", ("front", "back"), 3, _knee_alignment),
    ],
}