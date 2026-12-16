"""Owner-facing, bounded paired scenarios. This module has no model gateway."""

from .forecast import calibration, predict, score_forecasts
from .market import ResearchWorld
from .schema import VERSION, Plan, Spec, digest

KEYS = (
    "profit",
    "revenue",
    "expenses",
    "minutes",
    "units",
    "missed",
    "collected",
    "owner_minutes",
    "inquiries",
    "reserve_blocks",
    "rework",
)


def proposal(s):
    return Plan(
        segment=s.segment,
        ads=s.base_ads + s.marketing,
        price=100 + s.price_change,
        hires=s.hires,
        automate=s.automation,
        negotiate=s.negotiate,
        substitute=s.negotiate,
        reconcile=s.automation,
        repair="both" if s.automation else "none",
        respect_schedule=s.automation,
    )


def calculate(s, a, *, detail=False, forecast=False):
    w = ResearchWorld(s, detail=detail, exam=False)
    from app.services.simulation_brain import Brain

    brain = Brain(s.business)
    vintages = []
    for _ in range(s.months):
        if forecast:
            opening = w.daily[-85]["cash"] if len(w.daily) > 84 else s.cash * 100
            vintages.append((w.day, predict(w.daily, opening)))
        w.advance(a)
        brain.observe("close", w.monthly[-1])
    totals = {k: sum(m[k] for m in w.monthly) for k in KEYS}
    if w.cash + w.ar != s.cash * 100 + totals["profit"]:
        raise ArithmeticError("unbalanced settlement")
    return {
        "totals": dict(
            **totals, cash=w.cash, outstanding=w.ar, unbilled=w.unbilled, low=w.low
        ),
        "brain": brain.summary(),
        "monthly": w.monthly,
        "daily": w.daily if forecast else [],
        "first_shortfall": w.first_loss,
        "forecasts": score_forecasts(vintages, w.daily),
        "events": sorted(w.events, key=lambda e: e["minute"]),
    }


def gap(b, a):
    return {k: v - b["totals"][k] for k, v in a["totals"].items()}


def generate(spec: Spec):
    from .history import shadow

    fit = calibration(spec.history)
    s = spec
    if spec.history and spec.leads is None:
        s = spec.model_copy(update={"leads": max(1, fit["next"])})
    base = Plan(ads=s.base_ads)
    new = proposal(s)
    before = calculate(s, base, forecast=True)
    after = calculate(s, new, forecast=True)

    def paired(recipe):
        return gap(calculate(recipe, base), calculate(recipe, new))

    variants = [dict(name="Same market", **gap(before, after))]
    for label, update in (
        ("Less price sensitive", {"elasticity": max(0.2, s.elasticity * 0.65)}),
        ("More price sensitive", {"elasticity": min(5.0, s.elasticity * 1.45)}),
        ("Different demand", {"seed": (s.seed + 1) % 2147483648}),
        ("Costlier leads", {"acquisition": min(10000, s.profile().acquisition * 2)}),
    ):
        variants.append(dict(name=label, **paired(s.model_copy(update=update))))
    # Remove each intervention separately. Never sum interacting contributions.
    alternatives = []
    for label, field in [
        ("Advertising", "marketing"),
        ("Price", "price_change"),
        ("Hiring", "hires"),
        ("Workflow", "automation"),
        ("Supplier terms", "negotiate"),
    ]:
        if getattr(s, field):
            reduced = s.model_copy(
                update={field: False if field in ("automation", "negotiate") else 0}
            )
            alternatives.append(
                dict(name=label, **gap(calculate(reduced, proposal(reduced)), after))
            )
    alerts = []
    if s.segment != "base":
        reduced = s.model_copy(update={"segment": "base"})
        alternatives.append(
            dict(
                name="Market focus", **gap(calculate(reduced, proposal(reduced)), after)
            )
        )
        alerts.append(
            "Illustrative focus shift costs $250 and resets renewals and ad carryover. Segment assumptions are synthetic HVAC proxies."
        )
    if after["totals"]["low"] < s.reserve * 100:
        alerts.append("Cash falls below your reserve.")
    if after["totals"]["unbilled"]:
        alerts.append("Completed work remains unbilled.")
    if min(v["profit"] for v in variants) < 0 < max(v["profit"] for v in variants):
        alerts.append("The profit direction changes with assumptions.")
    if after["totals"]["missed"] > before["totals"]["missed"]:
        alerts.append("More commitments go unfilled.")
    if not alternatives:
        alerts.append(
            "Both plans are identical. Change a lever to test an alternative."
        )
    raw = spec.model_dump()
    return {
        "id": digest([VERSION, raw]),
        "engine": VERSION,
        "spec": raw,
        "assumptions": vars(s.profile()),
        "baseline": before,
        "proposal": after,
        "delta": gap(before, after),
        "sensitivity": variants,
        "drivers": alternatives,
        "alerts": alerts,
        "calibration": fit,
        "challenger": shadow(spec.history),
        "evidence": "synthetic",
        "execution_allowed": False,
        "units": "cents and minutes",
    }
