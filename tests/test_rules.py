from app.services.pose.rules import get_rule_set, supported_views
from app.services.pose.scoring import compute_score, evaluate


def sym(vis=0.9, **parts):
    """Same landmarks on both body sides: sym(hip=(x, y), knee=(x, y), ...)."""
    lms = {}
    for side in ("left", "right"):
        for part, pt in parts.items():
            lms[f"{side}_{part}"] = (pt[0], pt[1], vis)
    return lms


def check(rule_key, criterion_key, lms):
    crit = next(c for c in get_rule_set(rule_key) if c.key == criterion_key)
    return crit.check(lms)


STRAIGHT_LEG = dict(shoulder=(200, 150), hip=(200, 300), knee=(350, 300), ankle=(500, 300))


def test_every_exercise_has_rules_and_views():
    for key in ("knee_seated_extension", "knee_partial_squat", "shoulder_flexion",
                "shoulder_abduction", "back_glute_bridge", "back_bird_dog"):
        assert get_rule_set(key) and supported_views(key)
    assert get_rule_set("nonsense") is None


def test_knee_extension_pass_and_fail():
    assert check("knee_seated_extension", "knee_extension", sym(**STRAIGHT_LEG)).passed
    bent = dict(STRAIGHT_LEG, ankle=(350, 450))
    result = check("knee_seated_extension", "knee_extension", sym(**bent))
    assert not result.passed and result.mistake and result.correction


def test_unassessable_when_landmarks_missing_or_faint():
    assert check("knee_seated_extension", "knee_extension", {}) is None
    assert check("knee_seated_extension", "knee_extension", sym(vis=0.2, **STRAIGHT_LEG)) is None


def test_knee_alignment_detects_inward_knee():
    base = {"left_hip": (250, 300, .9), "right_hip": (350, 300, .9),
            "right_knee": (350, 450, .9), "left_ankle": (250, 600, .9), "right_ankle": (350, 600, .9)}
    collapsed = dict(base, left_knee=(300, 450, .9))
    aligned = dict(base, left_knee=(250, 450, .9))
    assert not check("knee_partial_squat", "knee_alignment", collapsed).passed
    assert check("knee_partial_squat", "knee_alignment", aligned).passed


def test_shoulder_arm_height():
    arm_out = {"left_hip": (300, 400, .9), "left_shoulder": (300, 200, .9),
               "left_elbow": (400, 200, .9), "left_wrist": (500, 200, .9)}
    assert check("shoulder_abduction", "arm_height", arm_out).passed
    assert check("shoulder_abduction", "elbow_straight", arm_out).passed
    arm_down = dict(arm_out, left_elbow=(300, 300, .9), left_wrist=(300, 400, .9))
    assert not check("shoulder_abduction", "arm_height", arm_down).passed


SQUAT_SIDE = dict(shoulder=(300, 100), hip=(300, 300), knee=(350, 450),
                  ankle=(300, 600), heel=(270, 620), foot_index=(380, 620))


def test_score_with_partial_views():
    rules = get_rule_set("knee_partial_squat")
    side = evaluate(rules, [{"index": 1, "view": "side", "landmarks": sym(**SQUAT_SIDE)}])
    assert compute_score(side) == 100
    assert [r["label"] for r in side if not r["assessed"]] == ["Knee alignment"]


def test_no_score_when_too_little_is_assessable():
    rules = get_rule_set("knee_partial_squat")
    front_only = {"left_hip": (250, 300, .9), "right_hip": (350, 300, .9),
                  "left_knee": (250, 450, .9), "right_knee": (350, 450, .9),
                  "left_ankle": (250, 600, .9), "right_ankle": (350, 600, .9)}
    results = evaluate(rules, [{"index": 1, "view": "front", "landmarks": front_only}])
    assert compute_score(results) is None
    assert evaluate(rules, [{"index": 1, "view": "side", "landmarks": None}])[0]["reason"]