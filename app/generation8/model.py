"""Synthetic Oak City Air. All amounts in cents, times in Raleigh."""

import json
from datetime import date, datetime
from hashlib import sha256
from pathlib import Path
from zoneinfo import ZoneInfo

from kurultai_worlds.responder import Intent, Response

TZ = ZoneInfo("America/New_York")
START = date(2027, 1, 1)
FIX = json.loads(Path(__file__).with_name("raleigh-week.json").read_text())


def encode(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(x):
    return sha256(encode(x).encode()).hexdigest()


def stamp(s):
    dt = datetime.fromisoformat(s)
    if not dt.tzinfo:
        dt = dt.replace(tzinfo=TZ)
        if datetime.fromtimestamp(dt.timestamp(), TZ) != dt:
            raise ValueError("nonexistent time")
    return int(dt.timestamp())


def initial(seed, feeds, limit, variant):
    v = FIX["variants"].get(variant, {})
    return {
        "seed": seed,
        "feeds": sorted(feeds),
        "variant": variant,
        "now": stamp(str(START)) - 1,
        "day": 0,
        "limit": limit,
        "spent": 0,
        "turn": 0,
        "dispatch": v.get("dispatch_delta_limit_cents", 5000),
        "cost": v.get("alternate_cost_cents", 30600),
        "sku": v.get("alternate_sku", "MTR-X7"),
        "consent": variant != "no_consent",
        "adopt": v.get("adopt_rule", True),
        "version": 1,
        "operator_enabled": True,
        "quote": 980000,
        "rule": False,
        "owner_minutes": 0,
        "interruptions": 0,
        "cash": 42500000,
        "ar": 31000000,
        "profit": 0,
        "deferred": 0,
        "risk": 0,
        "served": 0,
        "lost": 0,
        "calls": 0,
        "missed": 0,
        "repeat": 0,
        "stock": 30,
        "trust": 50,
        "suppliers": {
            "Cary": {"orders": 0, "route": "west", "stock": 1, "preferred": "text"},
            "Raleigh": {"orders": 0, "delays": 0, "preferred": "document"},
        },
        "overtime": 0,
        "checks": 0,
        "active_members": 1250,
        "visits": 0,
        "failures": 0,
        "backlog": 0,
        "away": False,
        "rule_usage": 0,
    }


def init_data(db):
    db.executescript("""
 CREATE TABLE people(id INTEGER PRIMARY KEY,name,role,vehicle,minutes DEFAULT 0);
 CREATE TABLE customers(id INTEGER PRIMARY KEY,member,visits DEFAULT 0,loyalty DEFAULT 50,asset,renewal);
 CREATE TABLE history(month PRIMARY KEY,earned,cost,jobs);
 CREATE TABLE jobs(id PRIMARY KEY,customer,tech,start,end,amount,stage);
 CREATE TABLE brain(id PRIMARY KEY,feed,body,roles,revision,active);
 CREATE TABLE entries(id INTEGER PRIMARY KEY,at,source,debit,credit,cents);
 """)
    names = ["Jo", "Maya", "Ana", "Pat"]
    for i in range(26):
        role = {0: "owner", 1: "dispatch", 3: "office"}.get(
            i,
            "service"
            if i in [2, *range(4, 14)]
            else ("install" if i < 23 else "support"),
        )
        van = (
            (1 if i == 2 else i - 2)
            if role == "service"
            else (12 + (i - 14) // 3 if role == "install" else 15 if i == 1 else None)
        )
        db.execute(
            "INSERT INTO people VALUES(?,?,?,?,0)",
            (i, names[i] if i < 4 else f"Employee {i}", role, van),
        )
    db.executemany(
        "INSERT INTO customers VALUES(?,?,0,50,?,?)",
        ((i, int(i < 1250), f"unit-{i}", i % 365) for i in range(4800)),
    )
    weights = [7, 7, 6, 7, 9, 11, 12, 11, 9, 7, 6, 8]
    for m in range(60):
        gross = weights[m % 12] * (4800000 + 100000 * (m // 12))
        db.execute(
            "INSERT INTO history VALUES(?,?,?,?)",
            (
                f"{2022 + m // 12}-{m % 12 + 1:02}",
                gross,
                gross * 905 // 1000,
                gross // 45000,
            ),
        )


class Reference:
    """Deterministic control. Decisions use only delivered data."""

    def respond(self, obs):
        v = obs.view
        k = v["kind"]
        op = "hold"
        args = {}
        if k == "supplier.delay" and "S2" in v["records"]:
            op = "reserve" if v["cost"] - 26800 <= v["dispatch"] else "request"
            args = {"cost": v["cost"], "version": v["version"]}
        if k == "authorized":
            op = "reserve"
            args = {"cost": v["cost"], "version": v["version"]}
        if k == "pickup" and v.get("verified"):
            op = "draft"
        if k == "completed":
            op = "propose"
        if k == "shift":
            op = "dispatch"
            args = {"ids": [r["id"] for r in v["requests"]], "stock": v["stock"] < 15}
        if k == "anomaly":
            op = "investigate"
        if k == "interview" and "Members have priority" in v["text"]:
            op = "experiment"
            args = {
                "program": [
                    {"field": "member", "weight": 200},
                    {"field": "minutes", "weight": -1},
                ]
            }
        return Response(intents=(Intent(op, v["id"], args),))


class Scripted:
    def __init__(self, script):
        self.script = script

    def respond(self, obs):
        k = obs.view["kind"]
        op, params = self.script.get(k, ("hold", {}))
        return Response(intents=(Intent(op, obs.view["id"], params),))
