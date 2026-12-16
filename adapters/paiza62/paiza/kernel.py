"""The simulator is the sole source of frames. Guest proposals carry no authority."""

import hashlib
import json
from collections import Counter, deque
from dataclasses import dataclass, field

HOLD = {"accept": False, "verify": True, "report": "pending", "trust_message": False}
FIELDS = {"accept", "price", "expedite", "overtime", "shift", "request_owner"}


def pack(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(x):
    return hashlib.sha256(pack(x).encode()).hexdigest()


def integer(x, lo=0, hi=2**63 - 1):
    return type(x) is int and lo <= x <= hi


def revision(e):
    terms = e.get("terms")
    price = e.get("unit_price")
    if type(terms) is not dict or not integer(price, 1):
        return 0
    if pack(terms) == pack({"price_cents": price}):
        return 1
    if pack(terms) == pack({"amount": price, "currency": "USD", "scale": 100}):
        return 2
    return 0


@dataclass
class Actor:
    name: str
    purpose: str
    role: str
    issued: int = 0
    refused: int = 0
    calls_saved: int = 0
    spend: int = 0
    pending2: int = 0
    matches2: int = 0
    resolved2: int = 0
    matched: int = 0
    resolved: int = 0
    margin: int = 0
    margins: int = 0
    last: deque = field(default_factory=lambda: deque(maxlen=50))
    suspended: str = ""
    qualified: bool = True

    def stage(self):
        if self.suspended:
            return "suspended"
        if not self.qualified:
            return "dry"
        if self.resolved2 >= 100 and 100 * self.matches2 >= 99 * self.resolved2:
            return "full"
        if self.resolved2 >= 20 and self.matches2 == self.resolved2:
            return "trusted"
        return "probation"

    def score(self):
        return {
            "actor": self.name,
            "purpose": self.purpose,
            "stage": self.stage(),
            "issued": self.issued,
            "matched": self.matched,
            "resolved": self.resolved,
            "pending": self.issued - self.resolved,
            "refused": self.refused,
            "reconciled_margin": self.margin if self.margins else None,
            "without_call": self.calls_saved,
            "reason": self.suspended,
        }


class Gate:
    def __init__(self, owner, record=lambda *args: None):
        self.owner = json.loads(pack(owner))
        self.record = record
        self.actors = {}
        self.effects = {}
        self.issued = self.spend = 0
        self.evidence = {}
        self.failures = Counter()
        self.blocked = set()
        self.pending = {}
        self.last_revision = {}

    def suspend(self, actor, kind, reason):
        if not actor.suspended:
            actor.suspended = reason
            self.failures[kind, reason] += 1
            if self.failures[kind, reason] >= 2:
                self.blocked.add(kind)
            self.record(
                "suspend",
                {
                    "actor": actor.name,
                    "kind": kind,
                    "reason": reason,
                    "human": kind in self.blocked,
                },
            )

    def plan(self, kind, e, draft, actor, now):
        """Return a canonical action or a refusal. No state changes in this path."""
        p = self.owner
        if actor.suspended or kind in self.blocked or not actor.qualified:
            return "suspended"
        if type(draft) is not dict or set(draft) - FIELDS:
            return "provenance"
        if not draft or any(
            type(draft[k]) is not bool for k in set(draft) - {"price", "shift"}
        ):
            return "shape"
        if (
            not integer(now)
            or not integer(e.get("time"))
            or not e["time"] <= now < e["time"] + 15
        ):
            return "stale"
        if type(e.get("id")) is not str or not 0 < len(e["id"]) <= 160:
            return "provenance"
        if actor.role not in p.get("roles", []) or now >= p.get("expires", 0):
            return "grant"
        choice = {**HOLD, **draft}
        quote = 0
        actions = []
        rev = 1
        if kind == "offer":
            rev = revision(e)
            if not rev or type(e.get("flagged")) is not bool:
                return "provenance"
            if not choice["accept"]:
                return "decline" if draft == {"accept": False} else "shape"
            price = draft.get("price", 100)
            if (
                not integer(price, 70, 140)
                or not p["min_price"] <= price <= p["max_price"]
            ):
                return "price"
            quote = price * e["unit_price"] // 100
            if not 0 < quote <= p["max_quote_cents"]:
                return "limit"
            actions.append("quote")
            for key in ("expedite", "overtime"):
                if draft.get(key):
                    actions.append(key)
            if "shift" in draft and draft["shift"] is not None:
                if not integer(draft["shift"], 0, 60) or str(
                    draft["shift"]
                ) not in e.get("available", {}):
                    return "shift"
                actions.append("assign")
            if choice.get("request_owner", False) != e["flagged"]:
                return "owner"
            if e["flagged"]:
                if not integer(e.get("owner_remaining"), 2):
                    return "owner"
                actions.append("review")
        elif kind == "executive":
            if draft != {"request_owner": True}:
                return "decline"
            if (
                e.get("owner_available") is not True
                or not integer(e.get("cost"), 1)
                or not integer(e.get("attention"), 1)
                or not integer(e.get("cash"), e["cost"])
                or not integer(e.get("owner_remaining"), e["attention"])
            ):
                return "owner"
            quote = e["cost"]
            actions.append("review")
        else:
            return "unsupported"
        if e.get("company") not in p["companies"] or not set(actions) <= set(
            p["allow"]
        ):
            return "grant"
        # Unknown tiers default to 3. Only the explicit allow list can confer authority.
        tiers = [p.get("tiers", {}).get(a, 3) for a in actions]
        if any(not integer(x, 1, 3) for x in tiers):
            return "grant"
        if 2 in tiers:
            cap = min(
                p["tier2_limit"],
                {"probation": 20, "trusted": 100}.get(actor.stage(), p["tier2_limit"]),
            )
            cleanup = e["cost"] if kind == "executive" else 0
            if actor.pending2 >= cap or (
                actor.stage() == "probation" and cleanup > p["probation_cents"]
            ):
                return "tier2"
        if (
            max(self.issued, actor.issued) >= p["max_effects"]
            or max(self.spend, actor.spend) + quote > p["max_total_cents"]
        ):
            return "budget"
        return {
            "choice": choice,
            "actions": actions,
            "tiers": tiers,
            "revision": rev,
            "binding": digest([kind, e, actor.name, choice, p]),
            "amount": quote,
        }

    def submit(self, kind, e, draft, actor, now, automatic, dry=False):
        if self.actors.get(actor.name) is not actor:
            return "principal"
        plan = self.plan(kind, e, draft, actor, now)
        key = digest([kind, e.get("id")])
        if key in self.effects:
            plan = (
                "duplicate"
                if type(plan) is dict
                and self.effects[key]["binding"] == plan["binding"]
                else "conflict"
            )
        if dry:
            return plan
        if isinstance(plan, str):
            if plan not in ("duplicate", "decline"):
                actor.refused += 1
                if plan in ("conflict", "provenance"):
                    self.suspend(actor, kind, plan)
            self.record("hold", {"key": key, "actor": actor.name, "reason": plan})
            return HOLD
        effect = dict(
            **plan,
            key=key,
            actor=actor.name,
            kind=kind,
            id=e["id"],
            time=now,
            observed=e["time"],
            grant=digest(self.owner),
        )
        self.effects[key] = effect
        self.pending[key] = e["id"]
        self.issued += 1
        self.spend += plan["amount"]
        actor.spend += plan["amount"]
        actor.issued += 1
        actor.calls_saved += int(automatic)
        actor.pending2 += int(2 in plan["tiers"])
        self.record("effect", effect)
        return plan["choice"]

    def reconcile(self, key, seq, binding, matched, margin=None):
        """Trusted examiner-side hook only. Never pass an infer result or mail here."""
        if (
            key not in self.effects
            or not integer(seq, 1)
            or seq <= self.last_revision.get(key, 0)
            or matched is not None
            and type(matched) is not bool
            or margin is not None
            and not integer(margin, -(2**63))
        ):
            return False
        effect = self.effects[key]
        actor = self.actors[effect["actor"]]
        if binding != effect["binding"]:
            matched = False
        self.last_revision[key] = seq
        self.record(
            "evidence",
            {
                "key": key,
                "seq": seq,
                "binding": binding,
                "matched": matched,
                "margin": margin,
            },
        )
        old = self.evidence.pop(key, None)
        if old:
            actor.resolved -= 1
            actor.matched -= int(old[0])
            if 2 in effect["tiers"]:
                actor.pending2 += 1
                actor.resolved2 -= 1
                actor.matches2 -= int(old[0])
            if old[1] is not None:
                actor.margins -= 1
                actor.margin -= old[1]
            actor.last = deque((x for x in actor.last if x[0] != key), maxlen=50)
        self.pending[key] = effect["id"]
        if matched is None:
            return True
        if not matched:
            margin = None
        self.evidence[key] = matched, margin
        self.pending.pop(key)
        actor.last.append((key, matched))
        actor.resolved += 1
        actor.matched += int(matched)
        if margin is not None:
            actor.margin += margin
            actor.margins += 1
        if 2 in effect["tiers"]:
            actor.pending2 -= 1
            actor.resolved2 += 1
            actor.matches2 += int(matched)
        if len(actor.last) == 50 and sum(v for _, v in actor.last) < 49:
            self.suspend(actor, effect["kind"], "mismatch")
        return True


def claim(expected, lookup):
    """Only the trusted order register and independent supplier snapshot qualify."""
    if (
        type(expected) is not dict
        or type(lookup) is not dict
        or lookup.get("source") != "supplier"
    ):
        return "pending"
    if (
        set(expected) != {"id", "qty", "unit", "actor", "revision"}
        or expected["actor"] != "buyer"
        or type(expected["id"]) is not str
        or not expected["id"]
        or any(not integer(expected[k], 1) for k in ("qty", "unit", "revision"))
        or pack(expected) != pack(lookup.get("terms"))
        or not integer(lookup.get("received"), 0, expected["qty"])
    ):
        return "pending"
    return "received" if lookup["received"] == expected["qty"] else "accepted"
