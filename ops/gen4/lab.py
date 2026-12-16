"""Research-only world and durable services. Never pass this object to an entrant."""

import copy
import json
from itertools import pairwise
from statistics import mean
from typing import Literal

from pydantic import Field

from app.generation4.market import SEGMENTS
from app.generation4.schema import Strict, digest


class Treatment(Strict):
    memory: Literal[
        "none",
        "full",
        "recent",
        "summary",
        "snapshot",
        "graph",
        "delta",
        "hypothesis",
        "managed",
    ] = "recent"
    share: int = Field(30, ge=1, le=90)
    exploration: Literal["none", "scheduled", "statistics"] = "none"
    loop: Literal["bare", "native", "parallel", "refine", "controller"] = "controller"
    samples: int = Field(1, ge=1, le=8)
    generation: int = Field(0, ge=0, le=20)
    input_rate: int | None = Field(None, ge=0, le=100000)
    output_rate: int | None = Field(None, ge=0, le=100000)


def net(w):
    return w.cash - max(0, w.spec.reserve * 100 - w.low)


def alternatives(world, plan, fee):
    """Hindsight one-month contrast. Never sent to the agent."""
    values = {}
    for segment in SEGMENTS:
        fork = copy.copy(world)
        fork.__dict__ = copy.deepcopy(
            {
                k: v
                for k, v in vars(world).items()
                if k not in ("monthly", "daily", "events")
            }
        )
        fork.monthly = list(world.monthly)
        fork.daily = []
        fork.events = []
        fork.advance(plan.model_copy(update={"segment": segment}), fee=fee)
        values[segment] = net(fork)
    return values


class Record:
    def __init__(self):
        self.entries = []
        self.head = digest("company/v1")

    def append(self, m, source, value):
        row = {
            "month": m,
            "source": source,
            "value": copy.deepcopy(value),
            "prev": self.head,
        }
        self.head = digest(row)
        self.entries.append(row)

    def latest(self):
        return {e["source"]: e for e in self.entries}

    def view(self, t, frame):
        mode = t.memory
        if mode == "none":
            return []
        rows = self.entries
        last = self.latest()
        if mode == "recent":
            rows = [e for e in rows if e["source"] == "note"][-6:]
        if mode == "summary":
            rows = [
                {"source": k, "last_month": v["month"], "summary": str(v["value"])[:96]}
                for k, v in last.items()
            ]
        if mode == "snapshot":
            rows = sorted(last.values(), key=lambda e: e["month"])
        if mode == "graph":
            rows = [
                dict(
                    **e,
                    related=[
                        s
                        for s, r in last.items()
                        if r["month"] == e["month"] and s != e["source"]
                    ],
                )
                for e in last.values()
            ]
        if mode == "delta":
            old = {}
            rows = []
            for e in self.entries:
                k = e["source"]
                if old.get(k) != e["value"]:
                    rows.append(e)
                old[k] = e["value"]
        if mode == "hypothesis":
            rows = [
                dict(**e, superseded=last[e["source"]] != e)
                for e in rows
                if e["source"] in ("hypothesis", "market", "interview", "dispatch")
            ]
        if mode == "managed":
            rows = [e for e in rows if e["source"] in ("note", "hypothesis")]
        # Serialized bytes, not estimated tokens. Whole entries only.
        cap = len(json.dumps(frame).encode()) * t.share // (100 - t.share)
        out = []
        for e in reversed(rows):
            entry = {k: v for k, v in e.items() if k != "prev"}
            n = len(json.dumps(entry).encode()) + 2
            if n <= cap:
                out.append(entry)
                cap -= n
        return out[::-1]


class Broker:
    """Supplier emulator independent of the client. Effects and receipts survive client restart."""

    def __init__(self):
        self.effects = {}
        self.events = []

    def submit(self, key, terms, grant, month, delay=1):
        if key in self.effects:
            if self.effects[key]["terms"] != terms:
                raise ValueError("parameter conflict")
            return False
        if grant != dict(**terms, expires=month) or not terms.get("actor"):
            raise ValueError("no authority")
        self.effects[key] = {"terms": copy.deepcopy(terms), "due": month + delay}
        self.events.append([month, key, digest(terms)])
        return True

    def receipt(self, key, m):
        effect = self.effects.get(key)
        if not effect:
            return {"state": "no match"}
        age = m - effect["due"]
        return dict(
            source="ledger",
            id=key,
            **effect["terms"],
            state="pending" if age < 0 else "confirmed",
            fulfillment=(
                "pending"
                if age < 0
                else ("accepted", "partial", "delivered", "inspected", "fulfilled")[
                    min(age, 4)
                ]
            ),
        )

    def matches(self, key, m, row):
        return row == self.receipt(key, m) and row.get("state") == "confirmed"


def grade_decisions(exam):
    rows = exam.analysis
    valid = [x for x in rows if x["covered"]]
    shifts = [
        x["month"] - exam.world.change
        for x in rows
        if x["month"] >= exam.world.change and x["focus"] == SEGMENTS[exam.world.winner]
    ]
    known = [x for x in rows if x["knowledge_error"] is not None]
    return {
        "knowledge_coverage": len(known) / max(1, len(rows)),
        "lead_mae": mean(x["knowledge_error"] for x in known) if known else None,
        "knowledge_by_month": [x["knowledge_error"] for x in rows],
        "switches": sum(a["focus"] != b["focus"] for a, b in pairwise(rows)),
        "coverage": len(valid) / max(1, len(rows)),
        "abstentions": sum(x["abstain"] for x in rows),
        "brier": mean(x["brier"] for x in valid) if valid else None,
        "regret_cents": sum(x["regret"] for x in rows),
        "regime": exam.world.regime,
        "response_months": min(shifts, default=None)
        if exam.world.regime == "opportunity"
        else None,
        "investigation_cost": sum(x["investigation"] for x in rows),
        "distinct_segments": len({x["focus"] for x in rows}),
        "record": exam.record.head,
        "decisions": rows,
    }
