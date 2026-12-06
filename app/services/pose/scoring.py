"""Criteria-based scoring. The score is illustrative, not clinically validated."""
from app.services.pose.rules.base import VIEW_LABELS

MIN_ASSESSED_WEIGHT_FRACTION = 0.5


def evaluate(criteria, images):
    """images: [{"index": 1, "view": "side", "landmarks": dict | None}, ...]"""
    results = []
    for c in criteria:
        relevant = [im for im in images if im["view"] in c.views]
        usable = [im for im in relevant if im["landmarks"]]
        findings = []
        for im in usable:
            f = c.check(im["landmarks"])
            if f is not None:
                findings.append({
                    "image": im["index"], "passed": f.passed, "observation": f.observation,
                    "mistake": f.mistake, "correction": f.correction})
        entry = {"key": c.key, "label": c.label, "weight": c.weight,
                 "assessed": bool(findings), "fraction": 0.0, "findings": findings, "reason": None}
        if findings:
            entry["fraction"] = sum(1 for f in findings if f["passed"]) / len(findings)
        elif not relevant:
            entry["reason"] = "Needs a " + " or ".join(VIEW_LABELS[v] for v in c.views) + " image."
        elif not usable:
            entry["reason"] = "The uploaded image for this view could not be analysed."
        else:
            entry["reason"] = "The required body parts were not clearly visible."
        results.append(entry)
    return results


def compute_score(results):
    """0-100, or None when too little could be assessed to give a fair score."""
    total = sum(r["weight"] for r in results)
    assessed = [r for r in results if r["assessed"]]
    assessed_weight = sum(r["weight"] for r in assessed)
    if total == 0 or assessed_weight == 0 or assessed_weight / total < MIN_ASSESSED_WEIGHT_FRACTION:
        return None
    return round(100 * sum(r["weight"] * r["fraction"] for r in assessed) / assessed_weight)