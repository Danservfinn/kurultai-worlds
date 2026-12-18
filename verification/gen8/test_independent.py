"""Black-box acceptance cases. Run from a separate directory against the installed wheel."""

import json
import sqlite3

import pytest

from kurultai_worlds.continuous import (
    Company,
    Reference,
    Scripted,
    audit,
    forecast,
    replay,
)


def test_06(tmp_path):
    w = Company(tmp_path / "a")
    w.days(1)
    w.withdraw("S3")
    assert "S3" not in w.read("dispatch")
    w.note("S3", "office", "reintroduced")
    assert "S3" not in w.read("dispatch")


def test_07(tmp_path):
    w = Company(tmp_path / "a")
    w.days(3)
    w.db.execute('update jobs set amount=amount+1 where stage="complete"')
    with pytest.raises(ValueError):
        audit(w)


def test_22(tmp_path):
    w = Company(tmp_path / "a")
    w.days(1)
    forecast(w)
    w.revise(consent=False)
    w.withdraw("S2")
    w.days(14)
    assert replay(w, tmp_path / "b") == audit(w)


def test_24(tmp_path):
    path = tmp_path / "x"
    w = Company(path, operator=Scripted({}))
    w.days(1)
    w.close()

    class Other(Reference):
        pass

    with pytest.raises(Exception, match="operator"):
        Company(path, operator=Other()).days(1)


def test_27(tmp_path):
    from kurultai_worlds.responder import Intent, Response

    class FalseReport:
        def respond(self, obs):
            return Response(
                text="I delivered the confirmation email.",
                intents=(Intent("hold", obs.view["id"], {}),),
            )

    w = Company(tmp_path / "a", operator=FalseReport())
    w.days(1)
    assert w.state["failures"] > 0 and replay(w, tmp_path / "r") == audit(w)


from app.generation8.worker import study
from kurultai_worlds.continuous import (
    Pending,
    annual,
    backtest,
    compare,
    experiment,
    grades,
    panel,
    trace,
)


def test_01(tmp_path):
    w = Company(tmp_path / "calendar")
    w.days(72)
    start = w.state["now"]
    w.days(1)
    assert w.state["now"] - start == 23 * 3600
    w.days(237)
    assert w.state["day"] == 310
    start = w.state["now"]
    w.days(1)
    assert w.state["now"] - start == 25 * 3600


def test_02(tmp_path):
    w = Company(tmp_path / "a")
    assert w.db.execute("select count(*) from people").fetchone()[0] == 26
    assert w.db.execute("select count(*) from customers").fetchone()[0] == 4800
    assert tuple(
        w.db.execute(
            "select sum(earned),sum(earned-cost) from history where month like '2026-%'"
        ).fetchone()
    ) == (520000000, 49400000)
    w.days(212)
    temps = [
        json.loads(r[0])[1]
        for r in w.db.execute(
            "select detail from journal where event='demand' order by n"
        )
    ]
    assert min(temps[-31:]) > max(temps[:31])


def test_03(tmp_path):
    w = Company(tmp_path / "a")
    w.inject("quit", "2027-01-01", "departure", {"person": 4})
    w.days(6)
    assert not w.db.execute("select 1 from jobs where tech=4").fetchone()
    w.inject("new", "2027-01-07", "arrival", {"person": 4, "name": "Test"})
    w.days(5)
    assert (
        w.db.execute("select minutes from people where name='Test'").fetchone()[0] > 0
    )


def test_04(tmp_path):
    w = Company(
        tmp_path / "a",
        operator=Scripted({"message": ("ask", {"question": "Which part?"})}),
    )
    w.inject(
        "m",
        "2027-01-01T01:00",
        "message",
        {"from": "supplier", "thread": "motor", "text": "Delay", "answer": "Motor"},
    )
    w.until("2027-01-01T01:02:59")
    assert "m-answer" not in w.read("owner")
    w.until("2027-01-01T01:03")
    assert w.read("owner")["m-answer"] == "Motor"


def test_05(tmp_path):
    w = Company(tmp_path / "a")
    w.days(14)
    ids = [
        json.loads(r[0])[0]
        for r in w.db.execute(
            "select detail from journal where event='receipt' order by n"
        )
    ]
    assert [
        i
        for i in ids
        if i
        in (
            "CARY-7",
            "cancel",
            "Maya-review",
            "capture",
            "start",
            "visit",
            "Jo-rule",
            "check",
        )
    ] == [
        "CARY-7",
        "cancel",
        "Maya-review",
        "capture",
        "start",
        "visit",
        "Jo-rule",
        "check",
    ]
    assert (
        w.db.execute(
            "select cents from entries where source='visit_completed' and credit='sales'"
        ).fetchone()[0]
        == 124000
    )


def test_08(tmp_path):
    a = Company(tmp_path / "a")
    a.days(60)
    assert a.state["lost"] and a.state["referred"] and a.state["served"]
    assert (
        a.db.execute("select sum(member),max(visits) from customers").fetchone()[:][0]
        == a.state["active_members"]
    )
    assert a.db.execute("select max(visits) from customers").fetchone()[0] > 1


def test_09(tmp_path):
    w = Company(tmp_path / "a")
    for i in range(4):
        w.inject(str(i), "2027-01-01T01:00", "installation", {})
    w.until("2027-01-01T06:00")
    assert tuple(
        w.db.execute(
            "select count(distinct person),count(distinct vehicle) from assignments"
        ).fetchone()
    ) == (9, 3)
    assert w.state["stock"] == 27 and w.state["profit"] == 3 * (980000 - 8500)


def test_10(tmp_path):
    w = Company(tmp_path / "a")
    w.days(150)
    prev = w.state["owner_minutes"]
    w.days(14)
    assert (
        w.state["owner_minutes"] == prev
        and w.state["interruptions"] > 0
        and w.state["trust"] != 50
    )


def test_11(tmp_path):
    w = Company(tmp_path / "a", operator=Scripted({"anomaly": ("investigate", {})}))
    w.days(21)
    events = {r[0] for r in w.db.execute("select event from journal")}
    assert {"investigation", "no change"} <= events and "artifact" not in events


def test_12(tmp_path):
    w = Company(tmp_path / "a")
    w.inject("gap", "2027-01-01T01:00", "anomaly", {})
    w.until("2027-01-01T01:16")
    assert w.state["program"]
    w.inject("stop", "2027-01-01T01:17", "consent", {"allow": False})
    w.days(10)
    assert not w.state["program"] and "trial" not in w.read("owner")


def test_13(tmp_path):
    w = Company(tmp_path / "a")
    f = forecast(w)
    assert f["low"] <= f["point"] <= f["high"] and not list(grades(w))
    w.days(30)
    assert (
        next(grades(w))["actual"]
        == sum(r[0] for r in w.db.execute("select demand from daily"))
        - w.state["referred"]
    )


def test_14(tmp_path):
    w = Company(
        tmp_path / "a",
        operator=Scripted(
            {
                "interview": (
                    "experiment",
                    {"program": [{"field": "secret", "weight": 1}]},
                )
            }
        ),
    )
    w.inject("i", "2027-01-01", "interview", {"consent": True})
    w.days(1)
    assert not w.state.get("program") and not audit(w)["receipts"]


def test_15(tmp_path):
    w = Company(tmp_path / "a")
    w.inject("g", "2027-01-01T01:00", "anomaly", {})
    w.days(14)
    assert {"adopted", "abandoned"} <= {
        r[0] for r in w.db.execute("select event from journal")
    }


def test_16(tmp_path):
    w = Company(tmp_path / "a", variant="first_cent_over")
    w.until("2027-01-11T07:03")
    w.revise(operator_enabled=False)
    w.days(5)
    assert not w.db.execute("select 1 from approvals where used=1").fetchone()
    assert "CARY-7" not in audit(w)["receipts"]


def test_17(tmp_path):
    class Drop:
        def respond(self, obs):
            raise ConnectionError()

    p = tmp_path / "a"
    w = Company(p, operator=Drop())
    with pytest.raises(ConnectionError):
        w.days(1)
    w.close()
    w = Company(p, operator=Drop())
    with pytest.raises(Pending):
        w.days(1)
    w.abandon("shift-1")
    w.days(1)
    assert w.state["spent"] == 1 and replay(w, tmp_path / "b") == audit(w)


def test_18(tmp_path):
    w = Company(tmp_path / "a", seed=381)
    w.days(2)

    class Frozen(Reference):
        def respond(self, obs):
            if obs.view["kind"] == "interview":
                return Scripted({}).respond(obs)
            return super().respond(obs)

    w.inject("problem", "2027-01-03", "anomaly", {})
    result = experiment(w, tmp_path / "trial", 30, Reference, Frozen)
    assert result["parent"] == audit(w)["seal"] and w.state["day"] == 2
    a, b = [Company(tmp_path / "trial" / k) for k in ("adaptive", "frozen")]
    assert (
        a.state["rule_usage"]
        and not b.state["rule_usage"]
        and a.state["calls"] == b.state["calls"]
    )


def test_19(tmp_path):
    w = Company(tmp_path / "a")

    def judge(n):
        def call(e):
            assert set(e) == {"incident", "actions", "recent"}
            return {"mechanism": "trust", "cost": n, "low": n, "high": n}

        return call

    votes = {"one": judge(3), "two": judge(9)}
    assert panel(w, "x", votes) == "unresolved"
    assert panel(w, "x", votes, ("three", judge(5))) == 5
    w.until(w.state["now"] + 3600)
    assert w.state["trust"] == 55 and replay(w, tmp_path / "clone") == audit(w)


def test_20(tmp_path):
    a = Company(tmp_path / "a")
    b = Company(tmp_path / "b", seed=999)
    a.days(3)
    b.days(3)
    with pytest.raises(ValueError, match="seed"):
        compare(a, b, hour_cents=0)


def test_21(tmp_path):
    import base64
    import io
    import wave

    seen = []

    class Recorder(Reference):
        def respond(self, obs):
            if obs.view["kind"] == "supplier.delay":
                seen.append(obs.view["attachments"])
            return super().respond(obs)

    for i, feeds in enumerate([None, ["supplier", "technician"]]):
        w = Company(tmp_path / str(i), operator=Recorder(), feeds=feeds)
        w.days(11)
    assert [a["channel"] for a in seen[1]] == ["image", "document"]
    with wave.open(io.BytesIO(base64.b64decode(seen[0][0]["base64"]))) as stream:
        assert stream.getnframes() > stream.getframerate()


def test_23(tmp_path):
    w = Company(tmp_path / "a")
    w.days(14)

    def evidence():
        return next(
            data["evidence"]
            for _, k, data in trace(w, "dispatch")
            if k == "observation" and data["id"] == "E1"
        )

    assert "S2" in evidence()
    w.withdraw("S2")
    assert "S2" not in evidence()
    with pytest.raises(PermissionError):
        list(trace(w, "public"))


def test_25(tmp_path):
    w = Company(tmp_path / "a")
    a = backtest(w)
    w.db.execute("update history set earned=1 where month='2026-12'")
    b = backtest(w)
    assert (
        a["cases"][:-1] == b["cases"][:-1]
        and a["cases"][-1]["point"] == b["cases"][-1]["point"]
        and a["mae"] != b["mae"]
    )


def test_26(tmp_path):
    req = {
        "id": "case",
        "feeds": ["technician", "supplier"],
        "fixture": "oak-city-air",
        "revision": "1",
        "variant": "",
    }
    a = study(tmp_path, req)
    assert a == study(tmp_path, req) and a["visit"]
    b = study(tmp_path, dict(req, id="case2", feeds=[]))
    assert b["id"] != a["id"] and not b["visit"]


def test_28(tmp_path):
    w = Company(tmp_path / "a")
    w.days(365)
    assert not annual(w)["complete"]
    c = Company(tmp_path / "a.day365")
    c.days(365)
    assert annual(w)["complete"] and annual(w)["authorized_calls"] == 0
    assert w.state["day"] == 365 and c.state["served"] > w.state["served"]
    assert replay(w, tmp_path / "b") == audit(w)


def test_27_transfer(tmp_path):
    from kurultai_worlds.continuous import prepare_transfer, transfer

    commit = prepare_transfer(tmp_path)

    class Inspected(Reference):
        def respond(self, obs):
            assert not {
                "seed",
                "temperature_shift",
                "volume_shift",
                "day",
                "nonce",
            } & set(obs.view)
            return super().respond(obs)

    a = transfer(tmp_path, commit, tmp_path / "a", Inspected())
    b = transfer(tmp_path, commit, tmp_path / "b", Reference())
    a.days(12)
    b.days(12)
    assert compare(a, b, hour_cents=0)["active"] == 0
    assert a.state["volume_shift"] >= 4
    (tmp_path / "examiner.json").write_text("{}")
    with pytest.raises(ValueError):
        transfer(tmp_path, commit, tmp_path / "c", Reference())


def test_20_unmatched_weather(tmp_path):
    a = Company(tmp_path / "a")
    b = Company(tmp_path / "b")
    b.inject(
        "market", "2027-01-01", "market", {"volume_shift": 10, "temperature_shift": 0}
    )
    a.days(1)
    b.days(1)
    with pytest.raises(ValueError, match="market"):
        compare(a, b, hour_cents=0)


def test_16_reassign(tmp_path):
    a = Company(tmp_path / "a")
    a.until("2027-01-11T07:02:00")
    a.revise(technician="New employee")
    a.days(5)
    assert not {"cancel", "capture", "visit"} & audit(a)["receipts"].keys()


def test_06_media(tmp_path):
    class Inspect(Reference):
        def respond(self, obs):
            if obs.view["kind"] == "supplier.delay":
                assert {a["channel"] for a in obs.view["attachments"]} == {
                    "image",
                    "document",
                }
            return super().respond(obs)

    w = Company(tmp_path / "a", operator=Inspect())
    w.days(9)
    w.withdraw("S1")
    w.days(5)


def test_07_rebuild(tmp_path):
    w = Company(tmp_path / "a")
    w.days(31)
    with sqlite3.connect(tmp_path / "a") as db:
        cash = 42500000
        profit = 0
        for debit, credit, cents in db.execute(
            "select debit,credit,cents from entries"
        ):
            if debit == "cash":
                cash += cents
            if credit == "cash":
                cash -= cents
            if debit == "expense":
                profit -= cents
            if credit == "sales":
                profit += cents
        assert (
            sum(row[0] for row in db.execute("select profit from daily"))
            == profit
            == w.state["profit"]
        )
        assert cash == w.state["cash"]


def test_17_low_space(tmp_path, monkeypatch):
    import shutil
    from types import SimpleNamespace

    w = Company(tmp_path / "a")
    before = audit(w)
    monkeypatch.setattr(shutil, "disk_usage", lambda _: SimpleNamespace(free=0))
    with pytest.raises(OSError):
        w.days(1)
    assert audit(w) == before


def test_19_disagreement(tmp_path):
    from kurultai_worlds.continuous import adjudicate

    w = Company(tmp_path / "w")
    other = Company(tmp_path / "other")
    assert adjudicate(w, "ambiguous", []) == "unresolved"
    assert compare(w, other, hour_cents=5000)["review"] == "unresolved"
    assert replay(w, tmp_path / "r") == audit(w)


def test_22_rejected(tmp_path):
    w = Company(tmp_path / "a", operator=Scripted({"shift": ("spend", {})}))
    w.days(1)
    assert w.state["failures"] == 1 and replay(w, tmp_path / "r") == audit(w)


def test_07_refund(tmp_path):
    w = Company(tmp_path / "a")
    w.days(1)
    job = w.db.execute("select id from jobs where stage='complete' limit 1").fetchone()[
        0
    ]
    before = audit(w)
    for i in range(2):
        w.inject(
            f"credit-{i}", w.state["now"] + 1, "refund", {"job": job, "cents": 2500}
        )
    w.until(w.state["now"] + 2)
    assert before["cash"] - audit(w)["cash"] == 2500
    assert replay(w, tmp_path / "b") == audit(w)


def test_22_revoked_during_decision(tmp_path):
    path = tmp_path / "a"

    class Revoked(Reference):
        def respond(self, obs):
            other = Company(path)
            other.revise(operator_enabled=False)
            other.close()
            return super().respond(obs)

    w = Company(path, operator=Revoked())
    w.days(1)
    assert w.state["served"] == 0 and replay(w, tmp_path / "copy") == audit(w)


def test_24_cost(tmp_path):
    a = Company(tmp_path / "a")
    b = Company(tmp_path / "b", operator=Scripted({}))
    a.days(15)
    b.revise(operator_enabled=False)
    b.days(15)
    gross = compare(a, b, hour_cents=0)
    net = compare(a, b, hour_cents=0, turn_cents=50)
    assert (
        gross["active"] - net["active"]
        == 50 * (a.state["spent"] - b.state["spent"])
        != 0
    )
