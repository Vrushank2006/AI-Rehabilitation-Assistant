"""Registry of exercise-specific rule sets, keyed by Exercise.rule_key."""
from app.services.pose.rules import back, knee, shoulder
from app.services.pose.rules.base import VIEW_LABELS, VIEW_ORDER

RULES = {}
for _module in (knee, shoulder, back):
    RULES.update(_module.RULES)


def get_rule_set(rule_key):
    return RULES.get(rule_key)


def supported_views(rule_key):
    """Views used by at least one criterion, in display order."""
    used = {v for c in RULES.get(rule_key, []) for v in c.views}
    return [v for v in VIEW_ORDER if v in used]