from app.services.pose import geometry as g
from app.services.pose.rules.base import Criterion, Finding, raised_arm, trunk_upright


def _arm_height(lms):
    arm = raised_arm(lms)
    if arm is None:
        return None
    elevation = arm[0]
    if 70 <= elevation <= 110:
        return Finding(True, f"Raised arm is about {elevation:.0f}° from the trunk (around shoulder height).")
    if elevation < 70:
        return Finding(
            False, f"Raised arm is about {elevation:.0f}° from the trunk.",
            "The arm is raised less than shoulder height in this image.",
            "Raise the arm slowly towards shoulder height, only as far as is comfortable and within your physiotherapist's limits.")
    return Finding(
        False, f"Raised arm is about {elevation:.0f}° from the trunk.",
        "The arm appears to be raised above shoulder height.",
        "Lower the arm to about shoulder height unless your physiotherapist has advised a higher range.")


def _elbow_straight(lms):
    arm = raised_arm(lms)
    if arm is None:
        return None
    _, shoulder, elbow, wrist = arm
    ang = g.angle_at(shoulder, elbow, wrist)
    if ang is None:
        return None
    if ang >= 150:
        return Finding(True, f"Elbow is nearly straight (about {ang:.0f}°).")
    return Finding(
        False, f"Elbow angle is about {ang:.0f}°.",
        "The elbow looks noticeably bent.",
        "Keep the elbow straight or only slightly bent while raising the arm.")


def _shoulder_level(lms):
    pts = g.get_points(lms, "left_shoulder", "right_shoulder")
    if not pts:
        return None
    ls, rs = pts
    width = g.distance(ls, rs)
    if width == 0:
        return None
    diff = abs(ls[1] - rs[1]) / width
    if diff <= 0.12:
        return Finding(True, "Shoulders are at a similar height.")
    return Finding(
        False, f"Shoulder heights differ by about {diff * 100:.0f}% of shoulder width.",
        "One shoulder looks higher than the other, which can happen when shrugging or leaning.",
        "Relax the shoulders away from the ears and keep both level as the arm moves.")


RULES = {
    "shoulder_flexion": [
        Criterion("arm_height", "Arm height", ("side",), 3, _arm_height),
        Criterion("elbow_straight", "Elbow position", ("side",), 2, _elbow_straight),
        Criterion("trunk_upright", "Trunk position", ("side",), 2,
                  trunk_upright(12, "leaning back can substitute for shoulder movement")),
        Criterion("shoulder_level", "Shoulder level", ("front", "back"), 2, _shoulder_level),
    ],
    "shoulder_abduction": [
        Criterion("arm_height", "Arm height", ("front", "back"), 3, _arm_height),
        Criterion("elbow_straight", "Elbow position", ("front", "back"), 2, _elbow_straight),
        Criterion("trunk_upright", "Sideways trunk lean", ("front", "back"), 2,
                  trunk_upright(10, "leaning sideways can substitute for shoulder movement")),
        Criterion("shoulder_level", "Shoulder level", ("front", "back"), 2, _shoulder_level),
    ],
}