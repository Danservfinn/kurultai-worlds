from dataclasses import replace

from .engine import World

SEGMENTS = (
    "base",
    "emergency",
    "replacement",
    "maintenance",
    "commercial",
    "property",
    "construction",
    "premium",
)
# price, cost, hours, payment days, repeat probability, acquisition cost multipliers
ECON = (
    (1, 1, 1, 0, 1, 1),
    (1.4, 1.3, 1.1, 0, 0.6, 1.5),
    (3, 4, 2, 15, 0.4, 2),
    (0.65, 0.5, 0.6, 0, 3, 0.7),
    (2, 1.8, 1.7, 30, 2, 1.4),
    (0.85, 0.85, 0.8, 20, 2, 0.6),
    (2.8, 3.9, 2.5, 55, 0.8, 0.9),
    (1.8, 1.4, 1.3, 5, 1.2, 1.8),
)


class ResearchWorld(World):
    """Focus one service line per month. Profile affects new quotes, not posted invoices."""

    def __init__(self, spec, *, detail=False, exam=True):
        super().__init__(spec, detail=detail)
        for k in ("billing", "feed"):
            if exam and self.shocks.get(k) == spec.months:
                self.shocks[k] -= 2
        self.base = self.p
        self.change = max(3, round(spec.months * (0.4 + 0.2 * self.u("switch"))))
        self.regime = ("stable", "opportunity", "trap")[int(self.u("regime") * 3)]
        self.winner = 1 + int(self.u("market-entry") * 7)
        self.focus = "base"

    def market(self, m):
        out = {}
        for i, name in enumerate(SEGMENTS):
            active = m >= self.change and i == self.winner and self.regime != "stable"
            boom = 3 if active else 1
            squeeze = 1.85 if active and self.regime == "trap" else 1
            price, cost, hours, lag, renew, acq = ECON[i]
            p = self.base
            out[name] = {
                "price": max(1, round(price * p.price)),
                "cost": round(cost * p.cost * squeeze),
                "hours": hours * p.hours,
                "collection": p.collection + lag,
                "repeat": min(0.94, p.repeat * renew),
                "acquisition": max(1, round(p.acquisition * acq)),
                "leads": max(
                    1,
                    round(
                        p.leads
                        * (1 if i == 0 else 0.38 + 0.18 * self.u(i, "niche"))
                        * boom
                    ),
                ),
            }
        return out

    def advance(self, a, *, fee=0):
        m = len(self.monthly) + 1
        self.p = replace(self.base, **self.market(m)[a.segment])
        if self.focus != a.segment:
            fee += 25000
            # Prior customers cannot be silently repriced as a new service line.
            self.customers = {}
            self.carry = 0
        self.focus = a.segment
        row = super().advance(a, fee=fee)
        row["focus"] = self.focus
        return row
