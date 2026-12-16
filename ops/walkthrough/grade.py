"""Rubric journey-v1 (desktop-and-walkthroughs.md, Grading contract). Frozen before the driver runs.

Outcome 40, orientation and clarity 20, efficiency 15, accessibility 15, recovery 10. Vetoes fail
the run whatever the score. An automated pass needs at least 85, every mandatory check and no veto.
"""

from __future__ import annotations

WEIGHTS = {"outcome": 40, "clarity": 20, "accessibility": 15, "recovery": 10}
PASS_SCORE = 85
VERSION = "journey-v1"


def grade(checks: dict[str, list[dict]], *, completed: bool, observed_actions: int, reference_actions: int,
          vetoes: list[str], mandatory: list[str]) -> dict:
    """checks: category -> [{"id", "status": pass|fail|unsupported|missing, "step"}]."""
    parts, incomplete = {}, []
    for cat, weight in WEIGHTS.items():
        items = checks.get(cat, [])
        if not items or any(c["status"] in ("missing", "unsupported") for c in items):
            incomplete.append(cat)
        passed = sum(1 for c in items if c["status"] == "pass")
        parts[cat] = round(weight * passed / len(items), 2) if items else 0.0
    parts["efficiency"] = round(15 * min(1, reference_actions / max(1, observed_actions)), 2) if completed else 0.0
    by_id = {c["id"]: c for cs in checks.values() for c in cs}
    unmet = [m for m in mandatory if by_id.get(m, {}).get("status") != "pass"]
    total = None if incomplete else round(sum(parts.values()), 2)
    if vetoes:
        result = "fail"
    elif incomplete:
        result = "inconclusive"
    elif unmet or not completed or total < PASS_SCORE:
        result = "fail"
    else:
        result = "pass"
    return {"rubric": VERSION, "result": result, "score": total, "parts": parts, "incomplete": incomplete,
            "unmet_mandatory": unmet, "vetoes": vetoes, "observed_actions": observed_actions, "reference_actions": reference_actions}
