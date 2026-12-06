"""Runs the full pipeline for one assessment and builds the report dict."""
from app.services.pose.detector import detect_landmarks
from app.services.pose.image_quality import check_quality
from app.services.pose.rules import get_rule_set, supported_views
from app.services.pose.rules.base import VIEW_LABELS
from app.services.pose.scoring import compute_score, evaluate

LIMITATIONS = [
    "This assessment analyses still images only. It cannot measure continuous movement, "
    "smoothness, speed, repetition count or whether the exercise was actually completed.",
    "The criteria and thresholds are preliminary, rule-based and not clinically validated. "
    "They must be reviewed by a qualified physiotherapist.",
    "The estimate depends on camera angle, lighting, clothing and how clearly the body is visible.",
    "This is not a medical diagnosis and does not prescribe treatment.",
]


def build_assessment(rule_key, exercise_name, images, detect=None):
    """images: [{"view": "side", "data": bytes}, ...] -> report dict (JSON-serialisable)."""
    criteria = get_rule_set(rule_key)
    if criteria is None:
        raise ValueError(f"No assessment rules for {rule_key!r}")
    detector = detect or detect_landmarks
    used_views = supported_views(rule_key)

    analysed, image_info = [], []
    for index, item in enumerate(images, start=1):
        quality = check_quality(item["data"])
        issues = list(quality.issues)
        landmarks = None
        if quality.ok:
            landmarks = detector(quality.image)
            if landmarks is None:
                issues.append("No body was detected. Make sure the whole body is visible and not hidden.")
        if item["view"] not in used_views:
            issues.append("This view is not used by the rules for this exercise.")
        analysed.append({"index": index, "view": item["view"], "landmarks": landmarks})
        image_info.append({
            "index": index, "view": item["view"], "view_label": VIEW_LABELS[item["view"]],
            "ok": quality.ok, "pose_detected": landmarks is not None, "issues": issues})

    results = evaluate(criteria, analysed)
    score = compute_score(results)
    assessed = [r for r in results if r["assessed"]]
    unassessed = [{"label": r["label"], "reason": r["reason"]} for r in results if not r["assessed"]]

    mistakes, corrections = [], []
    for r in assessed:
        for f in r["findings"]:
            if not f["passed"]:
                mistakes.append({"label": r["label"], "image": f["image"], "text": f["mistake"]})
                if f["correction"] and f["correction"] not in corrections:
                    corrections.append(f["correction"])

    suggestions = []
    if score is None:
        suggestions.append("Upload clearer images, or the views listed as not assessed, and try again.")
    elif score >= 80:
        suggestions.append("Most visible criteria matched. Keep following the exercise instructions.")
    else:
        suggestions.append("Review the correct posture and common mistakes on the exercise page, then retake the photos.")
    if unassessed and score is not None:
        suggestions.append("Add images from the missing views to assess more criteria.")
    suggestions.append("Ask a qualified physiotherapist to review this report before changing how you exercise.")

    status = "insufficient" if score is None else ("partial" if unassessed else "complete")
    return {
        "exercise": exercise_name, "status": status, "score": score,
        "score_note": "Illustrative score from preliminary posture criteria. Not a clinically validated rehabilitation score.",
        "items": [{"label": r["label"], "fraction": r["fraction"], "findings": r["findings"]} for r in assessed],
        "mistakes": mistakes, "corrections": corrections, "suggestions": suggestions,
        "unassessed": unassessed, "images": image_info, "limitations": LIMITATIONS,
    }