"""Latent worker behavior, interviews, succession and delivery capacity."""

from collections import Counter
from statistics import mean

from .state import clamp


def interview(f, who):
    candidates = [p for p in f.active if who == "auto" or who == p.id]
    if not candidates:
        return "unavailable"
    p = min(candidates, key=lambda x: (x.last_interview, x.id))
    if not p.consent or f.m - p.last_interview < 3:
        return "declined or unavailable"
    p.last_interview = f.m
    f.labor += 1
    p.trust = clamp(p.trust + 0.045)
    message = (
        "I'm spending too much time catching up."
        if p.fatigue > 0.55
        else {
            "balance": "I would value predictable shifts.",
            "growth": "I want a chance to lead a project.",
            "pay": "I want to discuss my compensation.",
            "autonomy": "I'd like more say over the way we work.",
        }[p.drive]
    )
    f.intel[p.id] = {"month": f.m, "message": message}
    return message


def team(f, policy, owner, specialists):
    for hire in list(f.recruit):
        if hire["start"] <= f.m:
            person = f.join(hire["role"])
            f.event("people", "joined", person=person.id, role=person.role)
            f.recruit.remove(hire)
    if policy.interview and owner:
        f.event("people", "conversation", response=interview(f, policy.interview))
    if policy.investigate == "staff":
        f.event("people", "pulse", responses=[interview(f, p.id) for p in f.active[:3]])
    capacity = Counter()
    members = f.active
    coached = min(1, owner / max(1, len(members) * 1.4))
    if f.last_org != policy.organization:
        f.event("knowledge", "workflow_change", workflow=policy.organization)
    friction = 0.87 if f.last_org != policy.organization else 1
    f.last_org = policy.organization
    mentor = policy.organization == "mentoring"
    pods = policy.organization == "pods"
    for p in members:
        p.tenure += 1
        ramp = min(1, 0.46 + p.tenure * 0.14 + f.docs * 0.32)
        p.skill = clamp(
            p.skill + 0.0006 * policy.coaching * (0.5 + coached), 0.65, 1.32
        )
        p.knowledge = clamp(p.knowledge + 0.012 + f.docs * 0.014 + 0.012 * mentor)
        p.fatigue = clamp(
            0.77 * p.fatigue
            + 0.17 * clamp(f.last_load - 0.78, 0, 0.62)
            + policy.overtime * 0.006
            - 0.018 * mentor
        )
        p.trust = clamp(
            0.93 * p.trust
            + 0.052
            - 0.025 * (policy.delivery == "rush")
            + 0.012 * coached
            - 0.014 * (f.backlog > 30)
        )
        fit = {
            "autonomy": pods,
            "balance": policy.overtime == 0,
            "growth": p.level > 1 or mentor,
            "pay": p.wage > p.initial_wage,
        }[p.drive]
        p.morale = clamp(
            0.82 * p.morale
            + 0.18
            * (
                0.51
                + 0.18 * fit
                + 0.12 * p.trust
                + 0.10 * coached
                - 0.40 * p.fatigue
                - 0.15 * (f.cash < 0)
            )
        )
        p.strain = p.strain + 1 if p.fatigue > 0.65 else 0
        absence = f.u("absent", p.id) < 0.04 + p.fatigue * 0.13
        hours = (152 - 32 * absence) + policy.overtime
        f.overtime += policy.overtime
        f.labor += hours
        f.expense("payroll", p.wage * (1 + 1.5 * policy.overtime / 160))
        effective = (
            hours
            * p.skill
            * ramp
            * (1 - 0.32 * p.fatigue)
            * (0.84 + 0.20 * p.morale)
            * friction
        )
        capacity[p.role] += effective * (
            1 - (policy.coaching + policy.document + policy.support) / 100
        )
        capacity["support"] += effective * policy.support / 100
    capacity["support"] += capacity["success"] + 0.40 * capacity["dispatcher"]
    capacity["engineer"] += specialists
    f.expense("specialists", specialists * 42)
    f.labor += specialists
    if members:
        f.docs = clamp(
            f.docs * 0.973
            + 0.0036 * policy.document
            + 0.008 * mentor
            + 0.003 * policy.coaching
        )
        f.knowledge_loss = max(0, f.knowledge_loss - 0.02 - 0.04 * f.docs)
    if pods:
        capacity["engineer"] *= 1.08
        capacity["support"] *= 0.91
    for k in list(capacity):
        capacity[k] *= (1 - 0.35 * f.knowledge_loss) * (1.07 if f.reorganized else 1)
    f.notes.update(
        owner_hours=owner,
        specialist_hours=specialists,
        coaching_hours=round(f.labor * policy.coaching / 100),
    )
    return capacity


def retention(f):
    members = f.active
    if not members:
        return
    old = max(members, key=lambda p: p.knowledge)
    for p in members:
        market = 0.042 if "poaching" in f.hits else 0.003
        risk = (
            market
            + max(0, 0.55 - p.morale) * 0.125
            + 0.032 * (p.strain > 2)
            + 0.025 * (p.trust < 0.35)
            + 0.14 * (f.cash < 0)
        )
        if ("attrition" in f.hits and p is old) or f.u("exit", p.id) < risk:
            p.active = False
            f.exits += 1
            loss = (1 - f.docs) * p.knowledge
            f.knowledge_loss = clamp(f.knowledge_loss + loss)
            f.event("people", "left", person=p.id, role=p.role)
            f.event("knowledge", "handoff_gap", lost_pct=round(loss * 100))
    f.notes["team_skill"] = round(mean(p.skill for p in members), 2)
    f.notes["knowledge_gap"] = round(100 * f.knowledge_loss)
