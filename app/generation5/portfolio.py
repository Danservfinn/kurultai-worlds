"""A single economic clock, competing companies, and a private event schedule."""

from collections import Counter
from copy import deepcopy

from app.generation4.engine import draw
from app.generation4.schema import digest

from . import authority
from .executives import CHALLENGES, controls
from .markets import operate
from .organization import retention, team
from .product import develop
from .schema import MONTHS, NAMES, SHOCKS, Decision, Policy, Recipe, Request
from .state import Firm


def schedule(spec):
    table = {(k, m): set() for k in spec.companies for m in range(1, MONTHS + 1)}
    if spec.conditions == "executive":
        # Same event calendar for both plans. Leave time for preparation and follow-up.
        kinds = sorted(
            {kind for kind, _ in CHALLENGES.values()},
            key=lambda kind: (draw(spec.seed, "executive", kind), kind),
        )
        for i, kind in enumerate(kinds):
            start = 3 + i * (MONTHS - 6) // (len(kinds) - 1)
            for k in spec.companies:
                table[k, start].add(kind)
    elif spec.conditions != "quiet":
        for k in spec.companies:
            for kind in SHOCKS:
                if kind == "recall" and k != "pantheo":
                    continue
                if kind in ("heatwave", "parts") and k not in ("hvac", "local"):
                    continue
                for i in range(2 if spec.conditions == "stress" else 1):
                    population = (
                        "macro"
                        if kind in ("recession", "owner_away", "poaching")
                        else k
                    )
                    start = 3 + int(draw(spec.seed, population, kind, i) * 52)
                    length = {
                        "recession": 4,
                        "competition": 3,
                        "demand_shift": 6,
                        "privacy": 3,
                        "poaching": 2,
                    }.get(kind, 1)
                    for m in range(start, start + length):
                        table[k, m].add(kind)
    for e in spec.shocks:
        for k in spec.companies:
            if e.company is None or e.company == k:
                for m in range(e.month, e.month + e.duration):
                    table[k, m].add(e.kind)
    return table


def observe(f):
    last = f.history[-1] if f.history else {}
    return {
        "name": NAMES[f.key],
        "cash": f.cash,
        "reserve": f.reserve,
        "receivables": f.ar,
        "loans": f.debt,
        "rolling": [
            {
                k: row[k]
                for k in (
                    "month",
                    "revenue",
                    "profit",
                    "cash",
                    "units",
                    "missed",
                    "churn",
                    "leads",
                )
            }
            for row in f.history[-3:]
        ],
        "reports": last.get("events", []),
        "metric": last.get("metrics", {}),
        "open_tickets": f.backlog,
        "open_reviews": sorted(f.issues),
        "roster": [
            {
                "id": p.id,
                "role": p.role,
                "tenure": p.tenure,
                "wage": p.wage,
                "level": p.level,
            }
            for p in f.active
        ],
        "development": {
            name: {
                "stage": project.stage,
                "estimated_remaining": max(0, project.hours - project.built),
                "requests": f.requests[name],
                "adoption_pct": round(project.adoption * 100),
            }
            for name, project in f.projects.items()
        },
        "debt_hours": round(f.debt_hours),
        "vehicles": len(f.vehicles),
        "accounts": len(f.accounts),
        "members": f.members,
        "review": f.ticket,
        "enterprise": f.enterprise,
        "opportunities": f.pipeline,
        "interviews": f.intel,
        "inventions": sorted(f.inventions),
        "closed": f.insolvent,
        "config": (f.saas or f.local).model_dump() if f.saas or f.local else None,
    }


class Portfolio:
    def __init__(self, spec: Recipe):
        self.spec = spec.model_copy(deep=True)
        self.m = 0
        self.firms = {k: Firm(k, spec) for k in spec.companies}
        self.treasury = spec.treasury
        self.handled = set()
        self.shared = set()
        self.schedule = schedule(spec)
        self.history = []
        self.opening = self.equity
        self.head = digest(["g5", spec.companies])

    @property
    def equity(self):
        return self.treasury + sum(f.equity for f in self.firms.values())

    def visible(self):
        if self.m >= MONTHS:
            raise ValueError("closed")
        return deepcopy(
            {
                "month": self.m + 1,
                "treasury": self.treasury,
                "owner_hours": self.spec.owner_hours,
                "specialist_hours": self.spec.specialist_hours,
                "review_policy": self.spec.reviews,
                "companies": {k: observe(f) for k, f in self.firms.items()},
                "shared": sorted(self.shared),
            }
        )

    def advance(self, decision: Decision, compute=0):
        if self.m >= MONTHS:
            raise ValueError("closed")
        if type(compute) is not int or compute < 0:
            raise ValueError("invalid cost")
        chosen = (
            set(decision.policies) | set(decision.requests) | set(decision.withdraw)
        )
        if chosen - self.firms.keys():
            raise ValueError("unknown company")
        if self.m == 59 and decision.requests:
            raise ValueError("no review period remains")
        self.m += 1
        m = self.m
        self.available = self.spec.owner_hours
        pool = self.spec.specialist_hours
        order = [k for k in decision.priority if k in self.firms]
        for k, f in self.firms.items():
            f.start(m, self.schedule[k, m])
            f.inventions.update(self.shared)
        for k in order:
            authority.review(self, self.firms[k], k in decision.withdraw)
        reports = {}
        for k in order:
            f = self.firms[k]
            p = decision.policies.get(k, Policy())
            if f.hits:
                f.event("operations", "conditions", conditions=sorted(f.hits))
            if f.debt:
                f.expense("interest", 0.006 * f.debt)
                due = min(f.debt, round(max(500, f.debt * 0.025)))
                f.cash -= due
                f.debt -= due
                f.notes["principal"] = due
            if not f.insolvent:
                if k in decision.requests:
                    authority.submit(f, decision.requests[k])
                elif (
                    p.replace_vacancies
                    and m < MONTHS
                    and k not in decision.withdraw
                    and self.spec.reviews != "hold"
                ):
                    missing = (
                        Counter(f.initial_roles)
                        - Counter(x.role for x in f.active)
                        - Counter(x["role"] for x in f.recruit)
                    )
                    if missing:
                        authority.submit(
                            f, Request(kind="hire", role=next(iter(missing)))
                        )
                owner = (
                    min(p.owner_hours, self.available)
                    if "owner_away" not in f.hits
                    else 0
                )
                specialist = min(pool, p.specialist_hours) if f.cash > 0 else 0
                self.available -= owner
                pool -= specialist
                if p.investigate != "none":
                    f.expense("investigation", 125)
                if (
                    f.price != p.price
                    or m == 1
                    or p.strategy != f.history[-1]["metrics"].get("strategy")
                ):
                    f.event("strategy", "position", market=p.strategy, price=p.price)
                f.notes["strategy"] = p.strategy
                controls(f, p)
                capacity = team(f, p, owner, specialist)
                for role in capacity:
                    capacity[role] *= f.capacity_factor
                develop(f, p, capacity)
                macro = (0.92 + 0.16 * draw(self.spec.seed, "economy", m)) * (
                    0.70 if "recession" in f.hits else 1
                )
                operate(f, p, capacity, macro)
                retention(f)
            if p.forecast_profit is not None:
                f.notes["forecast_error"] = abs(p.forecast_profit - (f.rev - f.cost))
                f.notes["brier"] = round(
                    (p.probability_positive - int(f.rev > f.cost)) ** 2, 5
                )
            reports[k] = f.close()
        # A provider bill is paid once at portfolio level and is never allocated twice.
        self.treasury -= compute
        profit = sum(x["profit"] for x in reports.values()) - compute
        before = self.history[-1]["equity"] if self.history else self.opening
        if before + profit != self.equity:
            raise ArithmeticError("portfolio imbalance")
        if (
            sum(f.transfers for f in self.firms.values())
            + self.treasury
            + compute
            + sum(r["compute"] for r in self.history)
            != self.spec.treasury
        ):
            raise ArithmeticError("transfer drift")
        result = {
            "month": m,
            "year": 2027 + (m - 1) // 12,
            "treasury": self.treasury,
            "profit": profit,
            "equity": self.equity,
            "cash": self.treasury + sum(f.cash for f in self.firms.values()),
            "revenue": sum(f.rev for f in self.firms.values()),
            "owner_hours": self.spec.owner_hours - self.available,
            "specialist_hours": self.spec.specialist_hours - pool,
            "compute": compute,
            "companies": reports,
        }
        self.head = digest([self.head, decision.model_dump(), result])
        self.history.append(result)
        return deepcopy(result)
