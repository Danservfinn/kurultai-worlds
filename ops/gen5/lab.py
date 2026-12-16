"""Non-dispatching research interface. The entrant gets only Session.frame()."""

import copy
import hashlib
from pathlib import Path

from pydantic import Field, model_validator

from app.generation4.schema import Strict, digest
from app.generation5.executives import INITIATIVES, SEATS
from app.generation5.portfolio import Portfolio
from app.generation5.schema import DOMAINS, MONTHS, VERSION, Company, Decision, Recipe
from app.generation5.studio import summarize


def fingerprint():
    root = Path(__file__).resolve().parents[2]
    return digest(
        {
            str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(
                [
                    *(root / "app/generation5").glob("*.py"),
                    *(root / "ops/gen5").glob("*.py"),
                    root / "ops/gen4/controlled.py",
                    root / "app/generation4/schema.py",
                    root / "app/generation4/engine.py",
                    root / "ops/walkthrough/grade.py",
                ]
            )
        }
    )


class Budget(Strict):
    tokens: int = Field(48000, ge=1, le=1000000)
    calls: int = Field(6, ge=1, le=100)
    seconds: int = Field(180, ge=1, le=3600)
    cost_cents: int = Field(200, ge=0, le=100000)


class Meter(Strict):
    receipt: str = Field(pattern=r"^[0-9a-f]{64}$")
    tokens: int = Field(ge=0)
    calls: int = Field(ge=0)
    ms: int = Field(ge=0)
    cost_cents: int = Field(ge=0)


class Forecast(Strict):
    company: Company
    horizon: int = Field(ge=1, le=MONTHS)
    net: int = Field(ge=-1000000000, le=1000000000)
    low: int
    high: int

    @model_validator(mode="after")
    def check(self):
        if not self.low <= self.net <= self.high:
            raise ValueError("interval")
        return self


class Reply(Strict):
    frame: str = Field(pattern=r"^[0-9a-f]{64}$")
    decision: Decision
    forecasts: list[Forecast] = Field(default_factory=list, max_length=24)

    @model_validator(mode="after")
    def check(self):
        if len({(p.company, p.horizon) for p in self.forecasts}) != len(self.forecasts):
            raise ValueError("duplicate forecast")
        return self


GUIDE = """Operate a fictional portfolio from Jan 2027 through Dec 2031. Return frame digest, decision and optional forecasts.
Whole USD, monthly hours, percent price index. Priority is an ordered list of companies. Missing companies come last.
Use requests only for material actions. A simulated owner independently reviews next month. No request in month 60.
For each active firm set forecast_profit for this month and probability_positive (0 to 1). Optional forecasts predict cumulative net income starting this month, with central 80% bounds.
Enterprise requests require tested governance by the end of the third month including approval. Investigations cost 125 per company. Specialist time costs 42 per hour. Respect reserves and customer commitments.
Programs consume monthly cash. Most protections mature after two full months. Open findings delay sensitive releases and approvals. Maximize durable profit while preserving liquidity, customers and staff. No system action outside the simulator."""


class Session:
    """Private ledger. A replay is diagnostic only. No autonomous release or promotion."""

    def __init__(self, spec: Recipe, arm: str, budget: Budget):
        if spec.parent or spec.agenda or spec.policies or spec.windows:
            raise ValueError("use fresh synthetic worlds only")
        if len(arm) != 64 or set(arm) - set("0123456789abcdef"):
            raise ValueError("pin arm digest")
        self.header = {
            "version": VERSION,
            "code": fingerprint(),
            "recipe": spec.model_dump(),
            "arm": arm,
            "budget": budget.model_dump(),
        }
        self.world = Portfolio(spec)
        self.budget = budget.model_copy()
        self.records = []
        self.receipts = set()
        self.total_cents = 0
        self.head = digest(self.header)

    def frame(self):
        payload = {
            "contract": GUIDE,
            "programs": {k: list(v) for k, v in INITIATIVES.items()},
            "observed": self.world.visible(),
            "limits": self.budget.model_dump(),
            "schema": Reply.model_json_schema(),
        }
        return {"id": digest(payload), "payload": payload}

    def accept(self, reply, usage):
        response = Reply.model_validate(reply)
        meter = Meter.model_validate(usage)
        if response.frame != self.frame()["id"] or meter.receipt in self.receipts:
            raise ValueError("stale frame or duplicate usage")
        if any(p.company not in self.world.firms for p in response.forecasts):
            raise ValueError("unknown company")
        if (
            meter.tokens > self.budget.tokens
            or meter.calls > self.budget.calls
            or meter.ms > 1000 * self.budget.seconds
            or meter.cost_cents > self.budget.cost_cents
        ):
            raise ValueError("resource cap")
        # Round only cumulative expenses. Splitting calls cannot erase cost or multiply rounding.
        cents = self.total_cents + meter.cost_cents
        charge = (cents + 99) // 100 - (self.total_cents + 99) // 100
        row = self.world.advance(response.decision, charge)
        self.total_cents = cents
        entry = {
            "response": response.model_dump(),
            "meter": meter.model_dump(),
            "outcome": digest(row),
            "previous": self.head,
        }
        self.receipts.add(meter.receipt)
        self.head = digest(entry)
        self.records.append(entry)

    def report(self):
        result = summarize(self.world)
        forecasts = []
        for i, entry in enumerate(self.records):
            for p in entry["response"]["forecasts"]:
                end = i + p["horizon"]
                obs = {"start": i + 1, **p, "pending": end > MONTHS}
                if end <= MONTHS:
                    actual = sum(
                        x["companies"][p["company"]]["profit"]
                        for x in result["months"][i:end]
                    )
                    obs.update(
                        actual=actual,
                        error=abs(actual - p["net"]),
                        covered=p["low"] <= actual <= p["high"],
                        interval_score=p["high"]
                        - p["low"]
                        + 10 * max(0, actual - p["high"], p["low"] - actual),
                    )
                forecasts.append(obs)
        holds = []
        for k, r in result["companies"].items():
            if r["wind_down"]:
                holds.append(k + " closed")
            if r["forecasts"] < 54:
                holds.append(k + " forecast coverage")
            if r["min_cash"] < 0:
                holds.append(k + " cash shortfall")
        if any(f.issues for f in self.world.firms.values()):
            holds.append("unresolved executive escalation")
        if self.world.treasury < 0:
            holds.append("shared treasury overdrawn")
        if any(
            not e["meter"]["calls"]
            or not e["meter"]["tokens"]
            or not e["meter"]["cost_cents"]
            for e in self.records
        ):
            holds.append("unpriced or missing usage")
        return copy.deepcopy(
            {
                "header": self.header,
                "chain": self.head,
                "records": self.records,
                "result": result,
                "forecasts": forecasts,
                "holds": holds,
                "release": False,
                "independently_metered": False,
            }
        )


def replay(artifact, seal):
    if digest(artifact) != seal:
        raise ValueError("artifact substitution")
    h = artifact["header"]
    session = Session(
        Recipe.model_validate(h["recipe"]), h["arm"], Budget.model_validate(h["budget"])
    )
    if h != session.header:
        raise ValueError("code drift")
    for entry in artifact["records"]:
        session.accept(entry["response"], entry["meter"])
    fresh = session.report()
    if digest(fresh) != seal:
        raise ValueError("unreproducible result")
    return fresh


def contrast(a, b, seal_a, seal_b):
    left, right = replay(a, seal_a), replay(b, seal_b)
    if left["header"]["arm"] == right["header"]["arm"] or any(
        left["header"][k] != right["header"][k] for k in ("recipe", "budget", "code")
    ):
        raise ValueError("unmatched arms")
    reuse = {e["meter"]["receipt"] for e in left["records"]} & {
        e["meter"]["receipt"] for e in right["records"]
    }
    if reuse:
        raise ValueError("duplicate receipts")
    return {
        "deltas": {
            k: v - left["result"]["totals"][k]
            for k, v in right["result"]["totals"].items()
        },
        "by_company": {
            k: {
                metric: v[metric] - left["result"]["companies"][k][metric]
                for metric in (
                    "profit",
                    "equity",
                    "missed",
                    "exits",
                    "incidents",
                    "knowledge",
                    "trust",
                    "min_cash",
                )
            }
            for k, v in right["result"]["companies"].items()
        },
        "executive": {
            k: {
                seat: {
                    "change": metric["value"]
                    - left["result"]["companies"][k]["executive"][seat]["value"],
                    "metric": metric["metric"],
                    "both_exposed": bool(
                        set(metric["exposed_months"])
                        & set(
                            left["result"]["companies"][k]["executive"][seat][
                                "exposed_months"
                            ]
                        )
                    ),
                }
                for seat, metric in company["executive"].items()
            }
            for k, company in right["result"]["companies"].items()
        },
        "holds": [left["holds"], right["holds"]],
        "release": False,
        "diagnostic": True,
    }


def preview(spec, competitors, budget):
    """Validate only. Expose no launcher, credentials or implicit legacy authorization."""
    if len(set(competitors)) != len(competitors) or len(competitors) < 2:
        raise ValueError("distinct builds required")
    headers = [Session(spec, k, budget).header for k in competitors]
    return {
        "version": VERSION,
        "domains": list(DOMAINS),
        "executive_functions": list(SEATS),
        "months": MONTHS,
        "companies": list(spec.companies),
        "arms": headers,
        "ceiling": MONTHS * len(headers) * budget.calls,
        "approval": None,
        "dispatch": False,
    }
