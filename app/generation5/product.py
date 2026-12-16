"""Bounded product backlog, synthetic task walkthroughs and invention experiments."""

from ops.walkthrough.grade import grade

from .schema import FEATURES
from .state import clamp


def walkthrough(f, name, project, task, candidate=True):
    """Synthetic journey through a proposed flow, graded by Kurultai's journey-v1 rubric."""
    reference = 3 if task == "first_use" else 5
    complexity = f.debt_hours / 800
    readiness = (
        0.56 + project.evidence * 0.17 + project.tests * 0.082 - complexity
        if candidate
        else 0.52
    )
    steps = []
    checks = {}
    for i, cat in enumerate(("clarity", "accessibility", "recovery", "outcome"), 1):
        limit = readiness + (0.17 if cat == "outcome" else 0)
        ok = f.u("ux", name, task, cat, project.revision) < limit
        steps.append({"step": i, "check": cat, "passed": ok})
        checks[cat] = [{"id": cat, "status": "pass" if ok else "fail", "step": i}]
    result = grade(
        checks,
        completed=steps[-1]["passed"],
        observed_actions=reference + sum(not s["passed"] for s in steps),
        reference_actions=reference,
        vetoes=[],
        mandatory=["outcome", "recovery", "accessibility"],
    )
    return {
        "flow": task,
        "feature": name,
        "steps": steps,
        "score": result["score"],
        "result": result["result"],
        "rubric": result["rubric"],
    }


def develop(f, p, capacity):
    engineer = capacity["engineer"]
    research = engineer * p.research / 100
    reliability = engineer * p.reliability / 100
    build = (engineer - research - reliability) * (0.55 + 0.45 * f.docs)
    if p.investigate == "customers":
        for name, project in f.projects.items():
            project.evidence = min(3, project.evidence + int(f.requests[name] >= 3))
        f.event("product", "discovery", requests=f.requests.copy())
    if p.investigate == "quality":
        reliability += 12
    if research > 0 and p.invention not in f.inventions:
        key = p.invention
        effort = f.research.get(key, 0) + research
        if effort >= 140:
            success = f.u("research", key) < 0.39 + 0.43 * f.docs
            if success:
                f.inventions.add(key)
            f.event("research", "experiment", capability=key, validated=success)
            effort = effort - 140 if success else effort * 0.27
        f.research[key] = round(effort, 2)
    if "automation" in f.inventions:
        for role in capacity:
            capacity[role] *= 1.12
    if "analytics" in f.inventions:
        build *= 1.18
    f.debt_hours = clamp(
        f.debt_hours + 0.06 * build + 4 + 0.18 * f.backlog - reliability * 0.64, 0, 650
    )
    probability = 0.015 + f.debt_hours / 1150
    f.incidents = int("outage" in f.hits or f.u("incident") < probability)
    if f.incidents:
        f.expense("incident", 180 + round(f.debt_hours * 4))
        f.event("engineering", "service_outage", debt_hours=round(f.debt_hours))
    f.notes.update(
        engineering=round(engineer),
        research_hours=round(research),
        maintenance=round(reliability),
    )
    blocked = f.issues.keys() & {"Security", "Privacy", "Compliance", "Quality", "AI"}
    for name, project in f.projects.items():
        if project.stage == "live":
            project.adoption = clamp(
                project.adoption + 0.09 + 0.025 * project.evidence - 0.045 * f.incidents
            )
        if project.stage == "pilot" and project.pilot_month < f.m:
            if f.incidents or f.u("pilot", name) < 0.16 - 0.04 * project.evidence:
                project.stage = "rework"
                project.built = max(0, project.hours - 48)
                f.event("product", "pilot_rollback", feature=name)
            elif blocked:
                f.event(
                    "governance", "release_hold", feature=name, reasons=sorted(blocked)
                )
            elif p.delivery != "hold":
                release(f, name, project)
    pending = [k for k, v in f.projects.items() if v.stage not in ("live", "pilot")]
    if not pending or p.feature == "pause" or build < 1:
        return
    name = (
        p.feature
        if p.feature in pending
        else max(pending, key=lambda k: f.requests[k] + f.projects[k].built / 12)
    )
    project = f.projects[name]
    if project.stage == "backlog":
        f.event(
            "product", "development_start", feature=name, title=FEATURES[f.key][name][0]
        )
    project.stage = "building"
    project.built += round(
        build * (1.32 if p.delivery == "rush" else 1) / (1 + f.debt_hours / 420)
    )
    if project.built < project.hours:
        return
    project.stage = "ready"
    if p.delivery == "hold":
        return
    if blocked:
        f.event("governance", "release_hold", feature=name, reasons=sorted(blocked))
        return
    project.revision += 1
    if p.delivery == "rush":
        f.debt_hours += 90
        f.event("engineering", "skipped_walkthrough", feature=name)
        release(f, name, project)
        return
    project.tests += 1
    journeys = []
    for task in ("first_use", "recover_error"):
        journeys.append(
            {
                "baseline": walkthrough(f, name, project, task, False),
                "candidate": walkthrough(f, name, project, task),
            }
        )
    passed = all(x["candidate"]["result"] == "pass" for x in journeys)
    f.event(
        "product",
        "ux_trial",
        feature=name,
        revision=project.revision,
        journeys=journeys,
        passed=passed,
    )
    if not passed:
        project.stage = "rework"
        project.built = max(0, project.hours - 40)
        project.evidence = min(3, project.evidence + 1)
        return
    project.passed_revision = project.revision
    if p.delivery == "pilot":
        project.stage = "pilot"
        project.pilot_month = f.m
        f.event("product", "limited_pilot", feature=name)
    else:
        release(f, name, project)


def release(f, name, project):
    project.stage = "live"
    project.adoption = 0.06 + 0.05 * project.evidence
    f.requests[name] = 0
    f.event("product", "released", feature=name, revision=project.revision)
