"""Paired owner scenarios. No adapters, credentials, private inputs or dispatcher."""

from statistics import mean

from app.generation4.schema import digest

from .executives import scorecard
from .portfolio import Portfolio
from .schema import DOMAINS, MONTHS, VERSION, Decision, Recipe


def standing(recipe: Recipe, m: int):
    policies = dict(recipe.policies)
    for window in recipe.windows:
        if window.start <= m <= window.end:
            policies[window.company] = window.policy
    return Decision(
        policies=policies,
        priority=recipe.priority,
        requests={a.company: a.request for a in recipe.agenda if a.month == m},
    )


def total(rows, field):
    return sum(row[field] for row in rows)


def outcomes(rows):
    final = rows[-1]
    events = [e for r in rows for e in r["events"]]

    def count(kind):
        return sum(e["kind"] == kind for e in events)

    known = [r["metrics"] for r in rows if "forecast_error" in r["metrics"]]
    return {
        "revenue": total(rows, "revenue"),
        "profit": total(rows, "profit"),
        "collections": total(rows, "collections"),
        "cash": final["cash"],
        "ar": final["ar"],
        "loans": final["debt"],
        "equity": final["equity"],
        "min_cash": min(r["cash"] for r in rows),
        "transfers": total(rows, "funding"),
        "cash_negative_months": sum(r["cash"] < 0 for r in rows),
        "wind_down": next((r["month"] for r in rows if r["insolvent"]), None),
        "units": total(rows, "units"),
        "missed": total(rows, "missed"),
        "workers": final["staff"],
        "labor": total(rows, "effort"),
        "overtime": total(rows, "overtime"),
        "exits": total(rows, "attrition"),
        "hires": count("joined"),
        "engagement": final["engagement"],
        "burnout_months": sum(r["burnout"] > 0 for r in rows),
        "trust": final["trust"],
        "knowledge": final["knowledge"],
        "fit": final["fit"],
        "retained_accounts": final["accounts"],
        "lost_accounts": total(rows, "churn"),
        "debt_hours": final["debt_hours"],
        "incidents": total(rows, "incidents"),
        "ux_trials": count("ux_trial"),
        "releases": count("released"),
        "new_capabilities": count("experiment")
        - sum(e["kind"] == "experiment" and not e["validated"] for e in events),
        "approvals": count("approved"),
        "denials": count("denied"),
        "expired": count("expired"),
        "stale": count("stale"),
        "withdrawn": count("withdrawn"),
        "forecasts": len(known),
        "mae": round(mean(x["forecast_error"] for x in known), 2) if known else None,
        "brier": round(mean(x["brier"] for x in known), 4) if known else None,
        "trailing_profit": total(rows[-12:], "profit"),
        "support_queue": final["customer_backlog"],
        "domain_events": {d: sum(e["domain"] == d for e in events) for d in DOMAINS},
    }


def summarize(world):
    rows = world.history
    if len(rows) != MONTHS:
        raise ValueError("Incomplete five-year record")
    companies = {k: outcomes(f.history) for k, f in world.firms.items()}
    for k, f in world.firms.items():
        cards = scorecard(f.history)
        scheduled = set().union(*(world.schedule[k, m] for m in range(1, MONTHS + 1)))
        companies[k]["executive"] = cards
        companies[k]["executive_coverage"] = {
            "scheduled": sum(c["challenge"] in scheduled for c in cards.values()),
            "exposed": sum(bool(c["exposed_months"]) for c in cards.values()),
            "followed_up": sum(
                c["before"] is not None and c["after_three_months"] is not None
                for c in cards.values()
            ),
        }
    annual = []
    for i in range(0, MONTHS, 12):
        block = rows[i : i + 12]
        annual.append(
            {
                "year": block[0]["year"],
                "revenue": total(block, "revenue"),
                "profit": total(block, "profit"),
                "cash": block[-1]["cash"],
                "equity": block[-1]["equity"],
                "owner_hours": total(block, "owner_hours"),
                "companies": {
                    k: outcomes(f.history[i : i + 12]) for k, f in world.firms.items()
                },
            }
        )
    totals = {
        "profit": total(rows, "profit"),
        "cash": rows[-1]["cash"],
        "treasury": world.treasury,
        "equity": world.equity,
        "compute": total(rows, "compute"),
        "revenue": total(rows, "revenue"),
        "owner_hours": total(rows, "owner_hours"),
        "specialist_hours": total(rows, "specialist_hours"),
        "min_cash": min(r["cash"] for r in rows),
        "missed": total(companies.values(), "missed"),
        "labor": total(companies.values(), "labor"),
        "exits": total(companies.values(), "exits"),
        "closed": sum(v["wind_down"] is not None for v in companies.values()),
        "trailing_profit": annual[-1]["profit"],
    }
    if totals["profit"] != world.equity - world.opening:
        raise ArithmeticError("five-year equity mismatch")
    return {
        "months": rows,
        "annual": annual,
        "companies": companies,
        "totals": totals,
        "head": world.head,
    }


def generate(recipe: Recipe):
    from app.services.simulation_brain import Brain

    brains = [Brain("portfolio"), Brain("portfolio")]
    control = Portfolio(recipe)
    variant = Portfolio(recipe)
    for m in range(1, MONTHS + 1):
        control.advance(Decision())
        variant.advance(standing(recipe, m))
        for brain, world in zip(brains, (control, variant)):
            brain.observe(
                "close",
                {
                    k: v
                    for k, v in world.history[-1].items()
                    if type(v) in (int, str, bool, float)
                },
            )
    baseline = summarize(control)
    proposal = summarize(variant)
    baseline["brain"], proposal["brain"] = [b.summary() for b in brains]
    delta = {k: v - baseline["totals"][k] for k, v in proposal["totals"].items()}
    raw = recipe.model_dump()
    return {
        "engine": VERSION,
        "id": digest([VERSION, raw]),
        "spec": raw,
        "units": "whole USD and hours",
        "evidence": "synthetic",
        "execution_allowed": False,
        "baseline": baseline,
        "proposal": proposal,
        "delta": delta,
    }
