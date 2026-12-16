"""Private synthetic state. No system I/O. Money is integer dollars."""

from dataclasses import dataclass
from statistics import mean

from app.generation4.engine import draw

from .schema import FEATURES, RESERVE, ROLES, START, WAGES


def clamp(n, lo=0, hi=1):
    return max(lo, min(hi, n))


@dataclass
class Person:
    id: str
    role: str
    wage: int
    skill: float
    knowledge: float
    drive: str
    initial_wage: int = 0
    trust: float = 0.65
    morale: float = 0.76
    fatigue: float = 0.1
    tenure: int = 12
    level: int = 1
    last_interview: int = -10
    consent: bool = True
    active: bool = True
    strain: int = 0


@dataclass
class Vehicle:
    id: int
    book: int
    wear: float
    miles: int = 0
    downtime: int = 0


@dataclass
class Project:
    hours: int
    built: int = 0
    evidence: int = 0
    revision: int = 0
    stage: str = "backlog"
    adoption: float = 0.0
    pilot_month: int = 0
    tests: int = 0
    passed_revision: int = 0


class Firm:
    def __init__(self, key, recipe):
        self.key = key
        self.seed = recipe.seed
        self.m = 0
        self.saas = recipe.saas if key == "saas" else None
        self.local = recipe.local if key == "local" else None
        roles = ROLES[key]
        if self.local:
            roles = ("technician",) * self.local.crew + ("dispatcher",)
        if self.saas:
            roles = ("engineer",) * self.saas.engineers + ("success",)
        self.staff = []
        for role in roles:
            self.join(role, False)
        self.initial_roles = tuple(roles)
        self.projects = {f: Project(hours) for f, (_, hours) in FEATURES[key].items()}
        self.requests = {f: 0 for f in self.projects}
        for i in range(65 if key == "parse" else 24):
            f = list(self.requests)[int(self.u("feedback", i) * 4)]
            self.requests[f] += 1
        self.vehicles = (
            [Vehicle(i, 32000, 0.13) for i in range(4)] if key == "pantheo" else []
        )
        self.goodwill = 0
        self.cash = recipe.starting_cash.get(key, START[key])
        self.debt = 64000 if key == "pantheo" else 0
        self.receivables = []
        self.opening = self.equity
        self.earnings = 0
        self.transfers = 0
        self.low = self.cash
        self.distress = 0
        self.insolvent = False
        self.history = []
        self.events = []
        self.commitments = []
        self.accounts = (
            {f"start-{i}": 0 for i in range(self.saas.accounts if self.saas else 120)}
            if key in ("parse", "saas")
            else {}
        )
        self.contracts = []
        self.pipeline = []
        self.members = 52 if key == "hvac" else 0
        self.parts = 54
        self.supply = []
        self.leadcarry = 0
        self.brand = 0.56
        self.fit = 0.5
        self.rival = 1
        self.debt_hours = 70
        self.docs = 0.3
        self.knowledge_loss = 0
        self.backlog = 6
        self.last_load = 0.78
        self.research = {}
        self.inventions = set()
        self.reorganized = False
        self.ticket = None
        self.jobs = []
        self.intel = {}
        self.enterprise = None
        self.renewals = 0
        self.next_renewal = 0
        self.last_org = "functional"
        self.recruit = []
        self.issues = {}
        self.prepared = {}
        self.growth = 0
        self.capacity_factor = 1
        self.price = 100
        self.closed = False

    def u(self, *keys):
        return draw(self.seed, "g5", self.key, self.m, *keys)

    @property
    def active(self):
        return [p for p in self.staff if p.active]

    @property
    def assets(self):
        return sum(v.book for v in self.vehicles) + self.goodwill

    @property
    def ar(self):
        return sum(a for _, a, _ in self.receivables)

    @property
    def equity(self):
        return self.cash + self.assets + self.ar - self.debt

    @property
    def reserve(self):
        return RESERVE[self.key]

    def join(self, role, new=True):
        i = len(self.staff)
        p = Person(
            f"{self.key}-{i}",
            role,
            WAGES[role],
            0.82 + 0.3 * self.u("skill", i),
            0.19 if new else 0.55 + 0.36 * self.u("expertise", i),
            ("autonomy", "growth", "balance", "pay")[int(self.u("motivation", i) * 4)],
            tenure=0 if new else 12 + i * 6,
            consent=self.u("consent", i) > 0.12,
        )
        if self.saas and role == "engineer":
            p.wage = self.saas.wage
        if self.local and role == "technician":
            p.wage = self.local.wage
        p.initial_wage = p.wage
        self.staff.append(p)
        return p

    def event(self, domain, kind, **details):
        self.events.append(dict(month=self.m, domain=domain, kind=kind, **details))

    def start(self, m, hits):
        self.m = m
        self.hits = hits
        self.events = []
        self.rev = self.cost = self.collected = self.movements = self.capex = 0
        self.expenses = {}
        self.open_cash = self.cash
        self.open_debt = self.debt
        self.missed = self.units = self.exits = self.incidents = self.overtime = 0
        self.new = self.churn = self.leads = self.calls = self.sales = 0
        self.labor = 0
        self.notes = {}
        remaining = []
        for due, value, ref in self.receivables:
            if due > m:
                remaining.append((due, value, ref))
            elif "payment_delay" in hits:
                remaining.append((m + 1, value, ref))
            elif self.u("default", ref) < 0.012:
                self.expense("bad_debt", value, False)
                self.event("finance", "write_off", amount=value)
            else:
                self.collected += value
                self.cash += value
        self.receivables = remaining

    def invoice(self, amount, lag=0):
        value = max(0, round(amount))
        if not value:
            return
        self.rev += value
        if lag or "payment_delay" in self.hits:
            self.receivables.append(
                (self.m + max(1, lag), value, f"{self.m}-{self.rev}")
            )
        else:
            self.collected += value
            self.cash += value

    def expense(self, category, value, cash=True):
        amount = round(value)
        if amount < 0:
            raise ArithmeticError("negative expense")
        self.cost += amount
        self.expenses[category] = self.expenses.get(category, 0) + amount
        if cash:
            self.cash -= amount

    def fund(self, amount):
        self.cash += amount
        self.transfers += amount
        self.movements += amount

    def enabled(self, feature):
        return self.projects[feature].adoption

    def close(self):
        profit = self.rev - self.cost
        self.earnings += profit
        self.notes.update(
            launches=sum(e["kind"] == "released" for e in self.events),
            acquired=int(bool(self.goodwill)),
            capabilities=len(self.inventions),
            capital_deployed=self.capex + max(0, self.movements),
        )
        self.event(
            "finance",
            "monthly_close",
            profit=profit,
            collections=self.collected,
            below_reserve=self.cash < self.reserve,
        )
        self.low = min(self.low, self.cash)
        if self.equity != self.opening + self.earnings + self.transfers:
            raise ArithmeticError("balance mismatch")
        if sum(self.expenses.values()) != self.cost:
            raise ArithmeticError("expense mismatch")
        self.distress = self.distress + 1 if self.cash < 0 else 0
        if self.distress >= 3 and not self.insolvent:
            self.insolvent = True
            self.event("finance", "wind_down", unfunded=-self.cash)
        active = self.active
        row = {
            "month": self.m,
            "opening": self.open_cash,
            "profit": profit,
            "revenue": self.rev,
            "expenses": self.expenses,
            "cash": self.cash,
            "collections": self.collected,
            "ar": self.ar,
            "assets": self.assets,
            "debt": self.debt,
            "equity": self.equity,
            "funding": self.movements,
            "capex": self.capex,
            "distress": self.distress,
            "insolvent": self.insolvent,
            "staff": len(active),
            "attrition": self.exits,
            "effort": round(self.labor),
            "overtime": round(self.overtime),
            "engagement": round(mean(p.morale for p in active) * 100) if active else 0,
            "trust": round(mean(p.trust for p in active) * 100) if active else 0,
            "burnout": sum(p.fatigue > 0.65 for p in active),
            "knowledge": round(self.docs * 100),
            "debt_hours": round(self.debt_hours),
            "incidents": self.incidents,
            "missed": self.missed,
            "units": self.units,
            "leads": self.leads,
            "new": self.new,
            "churn": self.churn,
            "customer_backlog": self.backlog,
            "brand": round(self.brand * 100),
            "fit": round(self.fit * 100),
            "accounts": len(self.accounts),
            "members": self.members,
            "fleet": len(self.vehicles),
            "inventions": sorted(self.inventions),
            "projects": {k: v.stage for k, v in self.projects.items()},
            "events": list(self.events),
            "metrics": self.notes,
        }
        row["debt_change"] = self.debt - self.open_debt
        row["cash_expenses"] = (
            self.cost
            - self.expenses.get("bad_debt", 0)
            - self.expenses.get("depreciation", 0)
        )
        if (
            self.cash
            != self.open_cash
            + self.collected
            + self.movements
            + row["debt_change"]
            - row["cash_expenses"]
            - self.capex
        ):
            raise ArithmeticError("cash mismatch")
        self.history.append(row)
        return row
