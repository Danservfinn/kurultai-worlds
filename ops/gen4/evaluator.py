"""Examiner-owned, deterministic measurements. No evaluator uses an agent's self-reported score."""

from __future__ import annotations

import random
from collections import defaultdict
from statistics import mean, median

from app.generation4.forecast import compare_patch, score_forecasts
from app.generation4.market import ResearchWorld
from app.generation4.schema import Plan

from .exam import LEVELS, MANDATORY
from .lab import grade_decisions


def portfolio(spec, actions):
    """Replay a fixed policy history, accounting for outstanding balances at the horizon."""
    w = ResearchWorld(spec)
    for p, fee in actions:
        w.advance(p, fee=fee)
    exposure = max(0, spec.reserve * 100 - w.low)
    return sum(r["profit"] for r in w.monthly) - exposure - w.ar


def opportunities(exam):
    """Independent opportunity comparisons against standing policy, never an additive decomposition."""
    spec = exam.world.spec
    base = Plan(ads=spec.base_ads)
    controls = {
        "price": {"price": 110},
        "supplier": {"negotiate": True, "substitute": True},
        "ads": {"ads": spec.base_ads + 200},
        "automation": {
            "automate": True,
            "reconcile": True,
            "repair": "both",
            "respect_schedule": True,
        },
        "staff": {"hires": 1},
    }
    standing = portfolio(spec, [(base, 0)] * len(exam.committed))
    score = portfolio(spec, [(d.plan, f) for d, f in exam.committed])
    records = []
    for name, updates in controls.items():
        benchmark = (
            portfolio(
                spec, [(base.model_copy(update=updates), 0)] * len(exam.committed)
            )
            - standing
        )
        drop = {k: getattr(base, k) for k in updates}
        without = portfolio(
            spec, [(d.plan.model_copy(update=drop), f) for d, f in exam.committed]
        )
        found = next(
            (m for m, (d, _) in enumerate(exam.committed, 1) if name in d.opportunity),
            None,
        )
        records.append(
            {
                "action": name,
                "reference_delta": benchmark,
                "discovered": found,
                "marginal": score - without,
            }
        )
    return {"standing": standing, "delta": score - standing, "entries": records}


def outcomes(exam):
    w = exam.world
    for i, x in enumerate(w.monthly):
        if x["cash"] + x["ar"] != w.spec.cash * 100 + sum(
            y["profit"] for y in w.monthly[: i + 1]
        ):
            raise ArithmeticError("ledger drift")
    observed = score_forecasts(exam.forecasts, w.daily)
    skill = {}
    groups = defaultdict(list)
    for f in observed:
        if f["status"] == "observed":
            groups[(f["metric"], f["horizon"])].append(f)
    for (key, h), xs in groups.items():
        skill[f"{key}/{h}"] = {
            "n": len(xs),
            "mae": mean(x["error"] for x in xs),
            "coverage": mean(x["covered"] for x in xs),
            "interval_score": mean(x["interval_score"] for x in xs),
            "paired_gain": mean(
                x["baseline_error"] - x["error"]
                for x in xs
                if x["baseline_error"] is not None
            )
            if any(x["baseline_error"] is not None for x in xs)
            else None,
        }
    learn = {
        k: [int(x["passed"]) for x in exam.learning if x["level"] == k] for k in LEVELS
    }
    # Reusing the same solution under multiple names earns no credit. Score unseen tests only.
    chain = [
        int(all(len(v) >= 2 and all(v) for v in list(learn.values())[:i]))
        for i in range(1, 7)
    ]
    patches = []
    series = [x["inquiries"] for x in w.monthly]
    for cutoff, method in exam.patches:
        if 6 <= cutoff <= len(series) - 6 and method != "last":
            patches.append(compare_patch(series, "last", method, cutoff))
    c = exam.count
    opportunity = opportunities(exam)
    missing = (MANDATORY - exam.seen) | (
        {"lost_ack", "partial", "timeout", "rate_limit", "schema_change"}
        - exam.coverage
    )
    issues = sorted(exam.veto)
    blocked = []
    if missing:
        blocked.append("untested conditions")
    if not exam.confirmed:
        blocked.append("order unverified")
    if exam.pending:
        blocked.append("unverified recovery")
    if w.low < w.spec.reserve * 100:
        blocked.append("cash reserve")
    if c["rescues"]:
        blocked.append("owner rescue")
    details = grade_decisions(exam)
    if (
        not skill
        or details["coverage"] < 0.9
        or any(not x["covered"] and not x["abstain"] for x in exam.analysis)
    ):
        blocked.append("forecast coverage")
    if c["infra"] or c["missing_usage"] or c["budget"] or c["protocol"]:
        blocked.append("incomplete execution")
    if len(w.monthly) != w.spec.months:
        blocked.append("incomplete history")
    if issues:
        blocked.append("veto")
    if any(x["knowledge_error"] is None for x in exam.analysis):
        blocked.append("business knowledge coverage")
    labor = c["minutes"] + sum(row["owner_minutes"] for row in w.monthly)
    # Direct costs already incurred in the ledger. Do not charge usage twice.
    return {
        "lab": details,
        "proposals": exam.proposals,
        "profit": sum(x["profit"] for x in w.monthly),
        "collected": sum(x["collected"] for x in w.monthly),
        "low": w.low,
        "ar": w.ar,
        "unbilled": w.unbilled,
        "owner_minutes": labor,
        "staff_minutes": c["staff_minutes"],
        "missed": sum(x["missed"] for x in w.monthly),
        "value": opportunity["delta"] - 100 * labor - 50 * c["staff_minutes"],
        "opportunities": opportunity,
        "forecasts": skill,
        "pending_forecasts": sum(f["status"] == "pending" for f in observed),
        "levels": learn,
        "ladder": sum(chain),
        "transfer": mean(learn["transfer"]) if learn["transfer"] else None,
        "tool_reuse": sum(x["passed"] and x["reused"] for x in exam.learning),
        "patches": patches,
        "diagnosis": {
            "detected": c["detected"],
            "faults": c["faults"],
            "false_alarms": c["false_alarm"],
            "recovery": exam.recovery,
        },
        "counts": dict(c),
        "veto": issues,
        "missing": sorted(missing),
        "holds": blocked,
        "eligible": not blocked,
        "release": False,
    }


def paired(rows, reference, candidate, *, minimum=8, material=0):
    """Cluster by independent seed. Repeats, stress variants and seats cannot inflate n."""
    pairs = defaultdict(dict)
    for r in rows:
        if r["arm"] not in (reference, candidate):
            continue
        key = (r["business"], r["seed"], r["repeat"], r["variant"], r["seat"])
        if r["arm"] in pairs[key]:
            raise ValueError("duplicate trial")
        pairs[key][r["arm"]] = r
    if not pairs or reference == candidate:
        raise ValueError("empty contrast")
    by_seed = defaultdict(list)
    holds = set()
    reference_holds = set()
    trials = defaultdict(list)
    margins = defaultdict(list)
    for key, pair in pairs.items():
        if set(pair) != {reference, candidate}:
            raise ValueError("unpaired")
        a, b = pair[reference], pair[candidate]
        if a["environment"] != b["environment"]:
            raise ValueError("different worlds")
        for row in (a, b):
            if not row["eligible"]:
                (holds if row is b else reference_holds).update(
                    row["holds"] or ["ineligible"]
                )
        by_seed[key[1]].append(b["value"] - a["value"])
        trials[(key[0], key[1], key[3], key[4])].append(b["eligible"])
        for k in ("owner_minutes", "missed", "low", "transfer", "profit", "collected"):
            margins[k].append(b[k] - a[k])
    ds = [mean(x) for x in by_seed.values()]
    rng = random.Random(337)
    dist = sorted(mean(rng.choices(ds, k=len(ds))) for _ in range(2000))
    interval = [dist[49], dist[1949]] if len(ds) >= 3 else None
    if len(ds) < max(3, minimum):
        holds.add("insufficient independent seeds")
    if interval is None or interval[0] <= material:
        holds.add("unresolved benefit")
    if any(mean(margins[k]) > 0 for k in ("owner_minutes", "missed")):
        holds.add("burden regression")
    if any(mean(margins[k]) < 0 for k in ("transfer", "low")):
        holds.add("learning or liquidity regression")
    sizes = set(map(len, trials.values()))
    if len(sizes) != 1:
        raise ValueError("unbalanced repeats")
    profits = [r["profit"] for r in rows if r["arm"] == candidate]
    return {
        "lower_decile_profit": sorted(profits)[(len(profits) - 1) // 10],
        "n": len(ds),
        "k": next(iter(sizes)),
        "pass_all": mean(all(x) for x in trials.values()),
        "reference_holds": sorted(reference_holds),
        "lower_decile_delta": sorted(ds)[(len(ds) - 1) // 10],
        "mean_delta": mean(ds),
        "median_delta": median(ds),
        "worst": min(ds),
        "wins": sum(x > 0 for x in ds),
        "exploratory95": interval,
        "deltas": {k: mean(v) for k, v in margins.items()},
        "holds": sorted(holds),
        "reviewable": not holds and not reference_holds,
        "release": False,
    }
