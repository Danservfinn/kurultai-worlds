import sqlite3

import pytest

from app.generation6.world import PROFILES, Recipe, run
from ops.gen6.runtime import Bridge


@pytest.mark.parametrize("k", PROFILES)
def test_operations(k):
    r = Recipe(company=k, months=1)
    x = run(r, replay=True)
    assert x["stats"]["done"] > 0 and x == run(r)
    assert x["profit"] > run(r.model_copy(update={"strategy": "idle"}))["profit"]


def test_runtime():
    def reply(p):
        if "id" in p["result"]:
            return {"ack": p["ack"], "op": "infer", "data": "test"}
        return {"ack": p["ack"], "op": "act", "data": {}}

    b = Bridge(reply, calls=1)
    r = run(Recipe(months=1), b, replay=True)
    assert (
        b.left == 0 and len(b.usage) == 1 and len(b.trace) > 2 * r["stats"]["incoming"]
    )
    with pytest.raises(sqlite3.DatabaseError):
        b.read("select * from sqlite_master")
    with pytest.raises(ValueError):
        b.read("delete from events")


def test_drift_and_timers():
    triggered = []

    def client(p):
        obj = p["result"]
        if type(obj) == dict and obj.get("id", "").startswith("timer"):
            triggered.append(p["time"])
        if type(obj) == dict and obj.get("id") == "1.0" and p["event"] == "offer":
            return {"op": "timer", "ack": p["ack"], "data": 3}
        return {"op": "act", "ack": p["ack"], "data": {"trust_message": True}}

    run1 = run(Recipe(months=1, noise="high"), Bridge(client))
    assert triggered and run1["vetoes"] > 0


def test_budget():
    def fixture(p):
        if p["result"].get("id"):
            return {"op": "infer", "ack": p["ack"], "data": "sample"}
        return {"op": "act", "ack": p["ack"], "data": {}}

    for price in ("A", "B"):
        b = Bridge(fixture, price=price, calls=2)
        for t in (1, 2, 100000):
            b.turn({"id": str(t), "time": t})
        assert len(b.usage) == 2 and b.left == 0
        assert b.usage[0]["cost_micro"] == 190 * (4 if price == "B" else 1)
