"""The only accepted scenario inputs. All amounts are whole synthetic USD."""

from typing import Literal, get_args

from pydantic import Field, model_validator

from app.generation4.schema import Strict

VERSION = "g5.0"
YEARS = 5
MONTHS = 12 * YEARS
Company = Literal["parse", "pantheo", "kurultai", "hvac", "saas", "local"]
COMPANIES = get_args(Company)
PORTFOLIOS = {
    "original": COMPANIES[:4],
    "saas": ("saas",),
    "local": ("local",),
    "pair": COMPANIES[4:],
    "all": COMPANIES,
}
NAMES = {
    "saas": "SaaS company",
    "local": "Local service SMB",
    "parse": "Parse Agents",
    "pantheo": "Pantheo",
    "kurultai": "Kurultai LLC",
    "hvac": "Raleigh HVAC",
}
DOMAINS = (
    "finance",
    "sales",
    "marketing",
    "operations",
    "product",
    "engineering",
    "people",
    "customer_success",
    "research",
    "strategy",
    "governance",
    "knowledge",
)
FEATURES = {
    "parse": {
        "onboarding": ("Guided first agent", 410),
        "governance": ("Enterprise approval console", 760),
        "integrations": ("Connector catalog", 550),
        "efficiency": ("Lower inference costs", 640),
    },
    "pantheo": {
        "onboarding": ("Contactless pickup", 175),
        "governance": ("Fleet inspection record", 190),
        "integrations": ("Partner reservations", 245),
        "efficiency": ("Predictive maintenance", 220),
    },
    "kurultai": {
        "onboarding": ("Self-serve setup", 460),
        "governance": ("Approval log", 510),
        "integrations": ("Reusable deployment kit", 630),
        "efficiency": ("Local inference routing", 390),
    },
    "hvac": {
        "onboarding": ("Instant booking", 210),
        "governance": ("Commercial work orders", 350),
        "integrations": ("Maintenance memberships", 320),
        "efficiency": ("Route optimization", 240),
    },
}
FEATURES["saas"] = {
    "onboarding": ("Guided activation", 370),
    "governance": ("Team controls", 570),
    "integrations": ("Integration marketplace", 510),
    "efficiency": ("Cloud cost reduction", 440),
}
FEATURES["local"] = {
    "onboarding": ("Online booking", 150),
    "governance": ("Quality checklists", 185),
    "integrations": ("Recurring service plans", 210),
    "efficiency": ("Crew routing", 175),
}
ROLES = {
    "local": ("technician", "technician", "dispatcher"),
    "saas": ("engineer", "engineer", "success"),
    "parse": ("engineer", "engineer", "engineer", "success"),
    "pantheo": ("operator",),
    "kurultai": ("engineer", "consultant", "consultant", "success"),
    "hvac": ("technician", "technician", "technician", "dispatcher"),
}
# monthly wages including burden
WAGES = {
    "engineer": 9500,
    "success": 4800,
    "operator": 3600,
    "consultant": 7900,
    "technician": 5400,
    "dispatcher": 3900,
}
START = {
    "saas": 280000,
    "local": 67000,
    "parse": 465000,
    "pantheo": 42000,
    "kurultai": 205000,
    "hvac": 112000,
}
ADS = {
    "saas": 2400,
    "local": 1200,
    "parse": 2100,
    "pantheo": 440,
    "kurultai": 1700,
    "hvac": 2400,
}
OVERHEAD = {
    "saas": 3600,
    "local": 3200,
    "parse": 4800,
    "pantheo": 690,
    "kurultai": 5600,
    "hvac": 6100,
}
RESERVE = {
    "saas": 30000,
    "local": 15000,
    "parse": 40000,
    "pantheo": 8000,
    "kurultai": 40000,
    "hvac": 28000,
}
Role = Literal[
    "engineer", "success", "operator", "consultant", "technician", "dispatcher"
]
Feature = Literal[
    "auto", "pause", "onboarding", "governance", "integrations", "efficiency"
]
Shock = Literal[
    "recession",
    "competition",
    "outage",
    "attrition",
    "payment_delay",
    "parts",
    "recall",
    "privacy",
    "owner_away",
    "poaching",
    "heatwave",
    "demand_shift",
    "it_failure",
    "security_event",
    "data_drift",
    "model_error",
    "contract_dispute",
    "compliance_review",
    "disruption",
    "accounting_error",
    "reputation",
    "supplier_failure",
    "quality_escape",
    "energy_spike",
    "succession",
]
SHOCKS = get_args(Shock)


class Policy(Strict):
    initiatives: list[
        Literal[
            "IT",
            "Security",
            "Privacy",
            "Data",
            "AI",
            "Legal",
            "Compliance",
            "Risk",
            "Audit",
            "Accounting",
            "Communications",
            "Procurement",
            "Quality",
            "Sustainability",
            "Growth",
            "Transformation",
            "Staff",
            "Treasury",
        ]
    ] = Field(default_factory=list, max_length=18)
    replace_vacancies: bool = True
    ads: int | None = Field(None, ge=0, le=40000)
    channel: Literal["search", "referral", "partner"] = "search"
    price: int = Field(100, ge=65, le=155)
    feature: Feature = "auto"
    delivery: Literal["test", "pilot", "rush", "hold"] = "test"
    reliability: int = Field(20, ge=0, le=100)
    research: int = Field(8, ge=0, le=75)
    invention: Literal["automation", "analytics", "platform"] = "automation"
    coaching: int = Field(4, ge=0, le=30)
    document: int = Field(5, ge=0, le=30)
    support: int = Field(10, ge=0, le=40)
    overtime: int = Field(0, ge=0, le=30)
    strategy: Literal["core", "enterprise", "adjacent", "partnership"] = "core"
    sales: Literal["standard", "discount", "premium"] = "standard"
    service: Literal["normal", "preventive", "expedite"] = "normal"
    organization: Literal["functional", "pods", "mentoring"] = "functional"
    owner_hours: int = Field(4, ge=0, le=40)
    specialist_hours: int = Field(20, ge=0, le=160)
    interview: str | None = Field(None, pattern=r"^(auto|[a-z]+-[0-9]{1,3})$")
    investigate: Literal["none", "customers", "competitor", "quality", "staff"] = "none"
    forecast_profit: int | None = Field(None, ge=-10000000, le=10000000)
    probability_positive: float | None = Field(None, ge=0, le=1)

    @model_validator(mode="after")
    def allocation(self):
        if len(set(self.initiatives)) != len(self.initiatives):
            raise ValueError("duplicate initiative")
        if self.reliability + self.research > 100:
            raise ValueError("Engineering exceeds capacity")
        if self.coaching + self.document + self.support > 70:
            raise ValueError("Team allocation exceeds 70%")
        if (self.forecast_profit is None) != (self.probability_positive is None):
            raise ValueError("Supply both forecasts")
        return self


class Request(Strict):
    kind: Literal[
        "hire",
        "raise",
        "promote",
        "vehicle",
        "credit",
        "transfer",
        "return_capital",
        "enterprise",
        "acquire",
        "restructure",
        "share_invention",
    ]
    role: Role | None = None
    person: str | None = Field(None, pattern=r"^[a-z]+-[0-9]{1,3}$")
    amount: int = Field(0, ge=0, le=150000)

    @model_validator(mode="after")
    def terms(self):
        if (self.kind == "hire") != (self.role is not None):
            raise ValueError("Hire requires role")
        if (self.kind in ("raise", "promote")) != (self.person is not None):
            raise ValueError("Personnel scope")
        if (self.kind in ("credit", "transfer", "return_capital")) != (self.amount > 0):
            raise ValueError("Amount scope")
        return self


class Agenda(Strict):
    company: Company
    month: int = Field(ge=1, le=MONTHS - 1)
    request: Request


class Event(Strict):
    company: Company | None = None
    month: int = Field(ge=1, le=MONTHS)
    duration: int = Field(1, ge=1, le=12)
    kind: Shock


class Window(Strict):
    company: Company
    start: int = Field(ge=1, le=MONTHS)
    end: int = Field(ge=1, le=MONTHS)
    policy: Policy


class Decision(Strict):
    policies: dict[Company, Policy] = Field(default_factory=dict)
    requests: dict[Company, Request] = Field(default_factory=dict)
    withdraw: list[Company] = Field(default_factory=list, max_length=len(COMPANIES))
    priority: list[Company] = Field(default_factory=lambda: list(COMPANIES))

    @model_validator(mode="after")
    def ordering(self):
        if len(set(self.priority)) != len(self.priority):
            raise ValueError("Duplicate priorities")
        self.priority.extend(k for k in COMPANIES if k not in self.priority)
        return self


class SaaS(Strict):
    accounts: int = Field(300, ge=1, le=2500)
    arpa: int = Field(99, ge=5, le=5000)
    churn_pct: float = Field(3.0, ge=0, le=40)
    trials: int = Field(120, ge=1, le=1500)
    conversion_pct: int = Field(13, ge=1, le=75)
    hosting_pct: int = Field(15, ge=1, le=80)
    engineers: int = Field(2, ge=1, le=15)
    overhead: int = Field(3600, ge=0, le=200000)
    wage: int = Field(9500, ge=1000, le=30000)


class Local(Strict):
    ticket: int = Field(310, ge=25, le=10000)
    inquiries: int = Field(125, ge=5, le=1200)
    hours: float = Field(2.5, ge=0.25, le=12)
    crew: int = Field(2, ge=1, le=25)
    repeat_pct: int = Field(26, ge=0, le=95)
    materials_pct: int = Field(18, ge=0, le=85)
    collection_days: int = Field(12, ge=0, le=120)
    overhead: int = Field(3200, ge=0, le=200000)
    wage: int = Field(4100, ge=1000, le=20000)


class Recipe(Strict):
    portfolio: Literal["original", "saas", "local", "pair", "all"] = "original"
    saas: SaaS = Field(default_factory=SaaS)
    local: Local = Field(default_factory=Local)

    @property
    def companies(self):
        return PORTFOLIOS[self.portfolio]

    seed: int = Field(910, ge=0, le=2147483647)
    treasury: int = Field(160000, ge=0, le=2000000)
    owner_hours: int = Field(28, ge=0, le=160)
    specialist_hours: int = Field(80, ge=0, le=320)
    reviews: Literal["standard", "conservative", "hold"] = "standard"
    conditions: Literal["normal", "stress", "quiet", "executive"] = "normal"
    shocks: list[Event] = Field(default_factory=list, max_length=32)
    starting_cash: dict[Company, int] = Field(default_factory=dict)
    policies: dict[Company, Policy] = Field(default_factory=dict)
    windows: list[Window] = Field(default_factory=list, max_length=64)
    agenda: list[Agenda] = Field(default_factory=list, max_length=60)
    priority: list[Company] = Field(default_factory=lambda: list(COMPANIES))
    parent: str | None = Field(None, pattern=r"^[a-f0-9]{64}$")

    @model_validator(mode="after")
    def check(self):
        if any(not 0 <= v <= 5000000 for v in self.starting_cash.values()):
            raise ValueError("Opening cash")
        if len(set(self.priority)) != len(self.priority):
            raise ValueError("Duplicate priorities")
        self.priority.extend(k for k in COMPANIES if k not in self.priority)
        if len({(a.month, a.company) for a in self.agenda}) != len(self.agenda):
            raise ValueError("One request per month per company")
        scope = set(self.companies)
        if (
            set(self.starting_cash)
            | set(self.policies)
            | {
                x.company
                for x in [*self.agenda, *self.windows, *self.shocks]
                if x.company
            }
        ) - scope:
            raise ValueError("Company outside portfolio")
        seen = set()
        for w in self.windows:
            keys = {(w.company, i) for i in range(w.start, w.end + 1)}
            if not keys or keys & seen:
                raise ValueError("Invalid or overlapping windows")
            seen.update(keys)
        if any(e.month + e.duration - 1 > MONTHS for e in self.shocks):
            raise ValueError("Shock outside horizon")
        return self
