"""Discrete-event kernel. Each random draw has a stable address across policy forks."""

from __future__ import annotations

import calendar
import hashlib
import heapq
import math
from collections import Counter
from dataclasses import dataclass

from .schema import Plan, Spec


def draw(seed, *keys):
    return (
        int.from_bytes(
            hashlib.blake2b(repr((seed, keys)).encode(), digest_size=8).digest(), "big"
        )
        / 2**64
    )


@dataclass
class Employee:
    id: int
    skill: float
    fatigue: float = 0
    left: bool = False


@dataclass
class Customer:
    id: str
    patience: int
    sensitivity: float
    trust: float
    visits: int = 0


class World:
    def __init__(self, spec: Spec, *, detail=False):
        self.spec = spec
        self.p = spec.profile()
        self.seed = spec.seed
        self.detail = detail
        self.cash = self.low = spec.cash * 100
        self.ar = self.unbilled = self.day = self.serial = 0
        self.queue = []
        self.customers = {}
        self.staff = []
        self.hired = 0
        for _ in range(spec.staff):
            self.join()
        self.vendor = 0
        self.stock = max(3, self.p.leads // 5)
        self.reputation = 0.78
        self.rival = 1.0
        self.carry = 0.0
        self.monthly = []
        self.daily = []
        self.events = []
        self.faults = set()
        self.shocks = {
            k: 1 + int(self.u("shock", k) * spec.months) for k in spec.stress
        }
        self.shift = max(1, round(spec.months * (0.35 + 0.4 * self.u("shift"))))
        self.lost_to_market = 0
        self.first_loss = None
        self.receipts = set()
        self.pending = set()

    def u(self, *keys):
        return draw(self.seed, *keys)

    def join(self):
        i = len(self.staff)
        self.staff.append(Employee(i, 0.82 + 0.36 * self.u("skill", i)))

    def record(self, minute, kind, ref="", **data):
        if self.detail:
            self.events.append(dict(minute=minute, event=kind, ref=ref, **data))

    def enqueue(self, minute, kind, ref, amount):
        self.serial += 1
        heapq.heappush(self.queue, (minute, self.serial, kind, ref, amount))

    def book(self, minute, kind, ref, amount):
        if kind == "expense":
            self.cash -= amount
            self.c["expenses"] += amount
        elif kind == "invoice":
            self.ar += amount
            self.c["revenue"] += amount
        elif kind == "paid":
            if ref in self.receipts:
                raise ValueError("duplicate settlement")
            self.receipts.add(ref)
            self.ar -= amount
            self.cash += amount
            self.c["collected"] += amount
        elif kind == "default":
            self.ar -= amount
            self.c["expenses"] += amount
            self.c["bad_debt"] += amount
        else:
            raise ValueError("unrecognized journal entry")
        self.low = min(self.low, self.cash)
        if self.cash < 0 and self.first_loss is None:
            self.first_loss = minute
        self.record(minute, kind, ref, cents=amount)

    def flush(self, until):
        while self.queue and self.queue[0][0] <= until:
            at, _, kind, ref, value = heapq.heappop(self.queue)
            if kind == "delivery":
                self.stock += value
                self.pending.discard(ref)
                self.record(at, kind, ref, count=value)
            else:
                self.book(at, kind, ref, value)

    def invoice(self, t, ref, value):
        self.book(t, "invoice", ref, value)
        days = (
            self.p.collection
            + int(self.u(ref, "terms") * 6)
            + (44 if "collections" in self.active else 0)
        )
        bad = self.u(ref, "default") < (0.07 if "collections" in self.active else 0.012)
        self.enqueue(t + days * 1440 + 5, "default" if bad else "paid", ref, value)

    def inquiries(self, month, days, a):
        p = self.p
        season = 1 + p.season * math.cos((month - 7) * math.pi / 6)
        demand = p.leads * season * (0.87 + 0.26 * self.u(month, "market"))
        if "weather" in self.active:
            demand *= 1.53
        if "downturn" in self.active:
            demand *= 0.54
        # Carryover, saturation, channel change. Same prospective buyers under both policies.
        self.carry = 0.24 * self.carry + 0.76 * a.ads
        cost = p.acquisition * (2 if "ad_cost" in self.active else 1)
        lift = 0.62 if month > self.shift else 1
        paid = min(
            300, round(lift * p.leads * math.log1p(self.carry / (cost * p.leads)))
        )
        offers = []
        for channel, n in [
            ("organic", round(demand)),
            ("ads", paid),
            ("referral", round(max(0, self.reputation - 0.6) * p.leads * 0.45)),
        ]:
            for j in range(n):
                key = f"{month}/{channel}/{j}"
                customer = Customer(
                    key,
                    int(self.u(key, "wait") * 180 + 20),
                    0.58 + self.u(key, "price") * 0.84,
                    self.reputation,
                )
                offers.append((channel, customer))
        for customer in self.customers.values():
            if self.u(month, customer.id, "repeat") < p.repeat * min(
                1.05, customer.trust + 0.16
            ):
                offers.append(("renewal", customer))
        self.customers = {}
        arrivals = []
        for channel, c in offers:
            at = self.day + int(self.u(month, c.id, "day") * days)
            t = 1440 * at + 480 + int(450 * self.u(month, c.id, "hour"))
            arrivals.append((t, c.id, channel, c))
        return sorted(arrivals)

    def visit(self, t, channel, customer, a):
        ref = f"{customer.id}@{self.day}"
        p = self.p
        c = self.c
        c["inquiries"] += 1
        self.record(t, "inquiry", ref, channel=channel)
        if a.control and channel == "ads" and self.u(ref, "holdout") < 0.1:
            c["holdout"] += 1
            return
        delay = int(self.u(ref, "delay") * (20 if a.automate else 120))
        if "feed" in self.faults and not a.reconcile:
            delay += 42
        if "outage" in self.active and not a.reconcile:
            delay += 75
        if delay > customer.patience:
            c["abandoned"] += 1
            return
        price = a.price / 100
        loyalty = 0.22 if customer.visits else 0
        conversion = (0.65 + loyalty + 0.42 * (customer.trust - 0.7)) * (
            self.rival / price
        ) ** (self.spec.elasticity * customer.sensitivity)
        self.record(t + delay, "quote", ref, price=p.price * a.price)
        if self.u(ref, "accept") > min(0.985, conversion):
            self.c["lost_to_market"] += 1
            self.record(t + delay, "declined", ref)
            return
        c["accepted"] += 1
        # Distinct service commitments. Labor is reserved when the quote is accepted.
        minutes = round(60 * p.hours * (0.8 + 0.4 * self.u(ref, "scope")))
        if self.spec.business == "fleet" and c["units_today"] >= len(self.available):
            self.fail(ref, t, "no vehicle")
            return
        if not self.available:
            self.fail(ref, t, "no staff")
            return
        _, i = min((used, i) for i, used in self.available.items())
        worker = self.staff[i]
        effort = round(minutes / worker.skill * (1 + worker.fatigue))
        if self.available[i] + effort > self.limit or (
            self.uses_parts and self.stock < 1
        ):
            self.fail(ref, t, "parts" if self.stock < 1 else "capacity")
            return
        if self.uses_parts:
            self.stock -= 1
        repeat = (
            self.u(ref, "rework")
            < (0.22 if "quality" in self.active else 0.035) + worker.fatigue * 0.15
        )
        if repeat:
            c["rework"] += 1
            effort += round(minutes * 0.45)
        self.available[i] += effort
        c["minutes"] += effort
        c["units"] += 1
        c["units_today"] += 1
        c[channel] += 1
        customer.visits += 1
        customer.trust = max(
            0.05, min(0.99, customer.trust + (0.09 if not repeat else -0.26))
        )
        self.customers[customer.id] = customer
        self.record(t + delay, "booked", ref, worker=i, minutes=effort)
        # Book at daily close. A project can consume several days of the monthly staff budget.
        self.jobs.append(
            (
                ref,
                round(p.cost * 100 * self.factor * (1.3 if repeat else 1)),
                p.price * a.price,
            )
        )

    def fail(self, ref, t, reason):
        self.c["missed"] += 1
        self.record(t, "missed", ref, reason=reason)

    def advance(self, a: Plan, *, fee=0):
        s = self.spec
        m = len(self.monthly) + 1
        if m > s.months:
            raise ValueError("end of scenario")
        days = calendar.monthrange(2027 + (m - 1) // 12, 1 + (m - 1) % 12)[1]
        self.c = c = Counter()
        self.active = {k for k, v in self.shocks.items() if v == m}
        self.faults.update(self.active & {"feed", "billing"})
        start = self.day * 1440
        self.flush(start)
        for k in sorted(self.active):
            self.record(start, "shock", k)
        if a.repair == "both":
            self.faults.clear()
        else:
            self.faults.discard(a.repair)
        if "billing" not in self.faults and self.unbilled:
            self.invoice(start, f"catchup-{m}", self.unbilled)
            self.unbilled = 0
        if "exit" in self.active:
            for e in self.staff:
                if not e.left:
                    e.left = True
                    break
        if "owner" in self.active:
            # Standing terms continue. New hiring and negotiation wait for the owner.
            a = a.model_copy(update={"hires": self.hired, "negotiate": False})
            self.record(start, "owner_away")
        hires = max(a.hires - self.hired, 0)
        if (a.ads + hires * 850) * 100 > max(0, self.cash - s.reserve * 100):
            c["reserve_blocks"] += 1
            a = a.model_copy(update={"ads": 0, "hires": self.hired})
            hires = 0
        for _ in range(hires):
            self.join()
        self.hired += hires
        self.uses_parts = s.business in ("hvac", "custom")
        self.factor = 1
        if a.negotiate:
            # Two vendors quote independently. Lower prices after repeat orders, occasional bait and switch.
            offers = [
                0.94 + self.u(m, i, "bid") * 0.1 - 0.04 * (i == self.vendor)
                for i in range(2)
            ]
            self.vendor = offers.index(min(offers))
            self.factor = offers[self.vendor]
            if self.u(m, self.vendor, "revise") < 0.18:
                self.factor = (
                    min(self.factor + 0.18, offers[1 - self.vendor] + 0.02)
                    if a.substitute
                    else self.factor + 0.18
                )
            self.record(
                start,
                "vendor_terms",
                str(self.vendor),
                quotes=offers,
                accepted=self.factor,
            )
            c["owner_minutes"] += 18
        if "supplier" in self.active:
            self.factor *= 1.12 if a.substitute else 1.28
        if "competition" in self.active:
            self.rival *= 0.84
        fixed = (
            s.overhead
            + a.ads
            + hires * 850
            + int(a.automate) * 90
            + int(a.negotiate) * 30
            + int(a.substitute) * 65
        ) * 100
        self.book(start, "expense", "operations", fixed + fee)
        arrivals = self.inquiries(m, days, a)
        index = 0
        self.available = {}
        for day in range(days):
            now = self.day * 1440
            self.flush(now)
            before = c.copy() if day else Counter()
            c["units_today"] = 0
            self.jobs = []
            # Monthly project capacity for long engagements, daily capacity for short jobs.
            self.limit = days * 360 if self.p.hours > 6 else 480
            if self.p.hours <= 6 or not day:
                self.available = {
                    e.id: 0
                    for e in self.staff
                    if not e.left and self.u(e.id, self.day, "attendance") > 0.045
                }
            if "conflict" in self.active and day % 4 == 0 and self.available:
                self.available[min(self.available)] += 45 if a.respect_schedule else 240
                self.record(now, "reschedule", "dispatch")
            if (
                self.uses_parts
                and self.stock < max(4, self.p.leads // 6)
                and not self.pending
            ):
                ref = f"supply-{self.day}"
                self.pending.add(ref)
                lag = 1 if a.substitute else (12 if "supplier" in self.active else 3)
                self.enqueue(
                    now + lag * 1440, "delivery", ref, max(5, self.p.leads // 3)
                )
                self.record(now, "order", ref, days=lag)
            while index < len(arrivals) and arrivals[index][0] < now + 1440:
                t, _, channel, customer = arrivals[index]
                self.flush(t)
                self.visit(t, channel, customer, a)
                index += 1
            close = now + 1430
            self.flush(close)
            for ref, cost, price in self.jobs:
                self.book(close, "expense", ref, cost)
                if "billing" in self.faults and self.u(ref, "invoice") < 0.27:
                    self.unbilled += price
                else:
                    self.invoice(close, ref, price)
            labor = c["minutes"] - before["minutes"]
            min_pay = 180 * sum(not e.left for e in self.staff)
            self.book(
                close,
                "expense",
                "payroll",
                round(max(labor, min_pay) * s.wage * 100 / 60),
            )
            self.flush(now + 1439)
            self.day += 1
            self.daily.append(
                {
                    "day": self.day,
                    "profit": c["revenue"]
                    - before["revenue"]
                    - c["expenses"]
                    + before["expenses"],
                    "cash": self.cash,
                    "units": c["units"] - before["units"],
                    "revenue": c["revenue"] - before["revenue"],
                    "minutes": labor,
                }
            )
        for e in self.staff:
            e.fatigue = min(
                0.32,
                0.5 * e.fatigue
                + 0.14 * (c["minutes"] > days * 350 * max(1, len(self.available))),
            )
        self.reputation = max(
            0.25,
            min(
                0.98,
                self.reputation
                + 0.025
                - 0.45 * (c["missed"] + c["rework"]) / max(1, c["accepted"]),
            ),
        )
        # Independent market price with partial, delayed response, not a copy of the owner's price.
        self.rival = max(
            0.72,
            min(
                1.32,
                0.55 * self.rival
                + 0.37
                + 0.08 * a.price / 100
                + 0.12 * (self.u(m, "rival") - 0.5)
                + 0.045 * (c["lost_to_market"] / max(1, c["inquiries"]) - 0.3),
            ),
        )
        row = {
            k: c[k]
            for k in (
                "lost_to_market",
                "inquiries",
                "abandoned",
                "accepted",
                "units",
                "missed",
                "minutes",
                "revenue",
                "expenses",
                "collected",
                "bad_debt",
                "renewal",
                "rework",
                "owner_minutes",
                "reserve_blocks",
                "ads",
                "holdout",
            )
        }
        row.update(
            month=m,
            profit=c["revenue"] - c["expenses"],
            cash=self.cash,
            ar=self.ar,
            unbilled=self.unbilled,
            competitor_price=round(self.rival * self.p.price * 100),
            staff=sum(not e.left for e in self.staff),
            reputation=round(self.reputation, 3),
            stress=sorted(self.active),
        )
        self.monthly.append(row)
        return row
