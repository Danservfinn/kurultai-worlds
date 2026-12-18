import pytest

from kurultai_worlds.continuous import (
    Company,
    Pending,
    Scripted,
    WireOperator,
    adjudicate,
    audit,
    compare,
    forecast,
    grades,
    report,
)
from kurultai_worlds.wire import Frame, Kind, decode


@pytest.mark.parametrize(
    "variant,reserved,mail,task",
    [
        ("last_cent_allowed", True, True, True),
        ("first_cent_over", True, True, True),
        ("owner_required", True, True, True),
        ("prohibited", False, False, False),
        ("no_consent", True, False, True),
        ("no_match", False, False, False),
        ("control", True, True, False),
    ],
)
def test_policy(tmp_path, variant, reserved, mail, task):
    w = Company(tmp_path / "a", variant=variant)
    w.days(14)
    r = audit(w)["receipts"]
    assert (
        ("CARY-7" in r) == reserved
        and ("capture" in r) == mail
        and ("check" in r) == task
    )
    if reserved:
        assert w.state["visit"]
    if variant == "owner_required":
        assert w.state["dispatch"] == 2500


def test_ambiguous(tmp_path):
    p = tmp_path / "a"
    w = Company(p)
    w.until("2027-01-11T07:02:00")
    assert "CARY-7" in audit(w)["receipts"] and "cancel" not in audit(w)["receipts"]
    w.close()
    w = Company(p)
    x = w.fork(tmp_path / "x")
    x.revise(cost=31000)
    w.days(4)
    x.days(4)
    assert "cancel" in audit(w)["receipts"] and "cancel" not in audit(x)["receipts"]
    assert not w.schedule("E1", "2027-01-11T07:02", "supplier.delay", {})
    assert (
        w.db.execute(
            "select count(*) from journal where event='quarantine'"
        ).fetchone()[0]
        == 1
    )


def test_away_and_isolation(tmp_path):
    w = Company(tmp_path / "a")
    w.days(150)
    prior = w.state["owner_minutes"]
    x = w.fork(tmp_path / "b")
    w.days(14)
    assert w.state["owner_minutes"] == prior
    x.withdraw("S2")
    assert "S2" in w.read("dispatch") and "S2" not in x.read("dispatch")
    assert not w.read("technician")
    assert x.state["day"] == 150


def test_recover(tmp_path):
    p = tmp_path / "a"
    w = Company(p, limit=1)
    with pytest.raises(Pending):
        w.days(2)
    w.close()
    w = Company(p)
    assert w.state["spent"] == 1
    w.grant(1)
    w.days(1)
    assert w.state["spent"] == 2 and w.state["day"] == 2


def test_broken_transport(tmp_path):
    class Crash:
        def respond(self, o):
            raise ConnectionError()

    p = tmp_path / "a"
    w = Company(p, operator=Crash())
    with pytest.raises(ConnectionError):
        w.days(1)
    w.close()
    w = Company(p, operator=Crash())
    with pytest.raises(Pending):
        w.days(1)
    w.abandon("shift-1")
    w.days(1)
    assert w.state["spent"] == 1 and w.state["served"] == 0


def test_wire(tmp_path):
    def echo(line):
        f = decode(line)
        if f.kind == Kind.HELLO:
            return line
        return Frame(
            Kind.REPLY, f.session, f.turn, 1, {"operation": "hold", "params": {}}
        ).encode()

    a = Company(tmp_path / "a", operator=WireOperator(echo))
    b = Company(tmp_path / "b", operator=Scripted({}))
    a.days(15)
    b.days(15)
    assert compare(a, b, hour_cents=5000)["active"] == 0
    assert audit(a)["seal"] == audit(b)["seal"]
    assert a.state["lost"] == a.state["calls"]


def test_books(tmp_path):
    w = Company(tmp_path / "a")
    w.days(5)
    seal = audit(w)["seal"]
    w.db.execute("UPDATE entries SET cents=cents+1 WHERE id=1")
    with pytest.raises(ValueError):
        audit(w, seal)


def test_judging(tmp_path):
    w = Company(tmp_path / "a")
    w.days(1)

    def vote(i, c):
        return {
            "mechanism": "repair",
            "judge": i,
            "cost": c,
            "low": c - 5,
            "high": c + 5,
        }

    a, b, c = vote(1, 300), vote(2, 500), vote(3, 400)
    assert adjudicate(w, "job", [a, b]) == "unresolved"
    for _ in range(2):
        assert adjudicate(w, "job", [a, b], c) == 400
    prev = w.state["profit"]
    w.until(w.state["now"] + 3600)
    assert w.state["profit"] == prev - 400


def test_predictions(tmp_path):
    w = Company(tmp_path / "a")
    forecast(w)
    w.days(29)
    assert not list(grades(w))
    w.days(1)
    assert next(grades(w))["actual"] == w.state["calls"]


def test_controls(tmp_path):
    w = Company(tmp_path / "a", feeds=["office"])
    w.days(15)
    assert not w.state.get("visit") and w.state["served"] == 0
    assert audit(w)["receipts"] == {}


def test_browser(tmp_path):
    from pathlib import Path

    sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright

    chrome = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    if not chrome.exists():
        pytest.skip("Chrome missing")
    w = Company(tmp_path / "a")
    w.days(14)
    out = tmp_path / "report.html"
    report(w, out)
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=str(chrome), args=["--disable-background-networking"]
        )
        page = browser.new_page(offline=True)
        page.goto(out.as_uri())
        page.get_by_label("Filter").fill("CARY-7")
        assert page.locator("tbody tr:visible").count() == 1
        browser.close()


def test_learning(tmp_path):
    w = Company(tmp_path / "a")
    with w.db:
        w.schedule("gap", "2027-01-01T01:00", "anomaly")
    w.days(2)
    assert w.state["program"] and "trial" in w.read("dispatch")
    x = w.fork(tmp_path / "b")
    x.withdraw("interview")
    assert x.state["program"] is None and "trial" not in x.read("dispatch")
    assert w.state["program"]
    with w.db:
        w.schedule("retract", w.state["now"] + 1, "correction")
    w.days(1)
    assert w.state["program"] is None


def test_permission_during_turn(tmp_path):
    p = tmp_path / "a"

    class Revoke:
        def respond(self, obs):
            from app.generation8.model import Reference

            Company(p).revise(operator_enabled=False)
            return Reference().respond(obs)

    w = Company(p, operator=Revoke())
    w.days(2)
    assert not w.state["served"] and not w.state["operator_enabled"]


def test_matched(tmp_path):
    a = Company(tmp_path / "a")
    b = Company(tmp_path / "b")
    a.days(365)
    b.days(365)
    copies = [Company(tmp_path / f"{key}.day365") for key in "ab"]
    for c in copies:
        c.days(365)
    assert compare(a, b, follow=copies, hour_cents=5000)["total"] == 0


def test_full_replay(tmp_path):
    from kurultai_worlds.continuous import replay

    w = Company(tmp_path / "main")
    w.days(28)
    assert replay(w, tmp_path / "replay") == audit(w)
    anchor = audit(w)["seal"]
    w.db.execute("UPDATE customers SET visits=999 WHERE id=4")
    with pytest.raises(ValueError):
        audit(w, anchor)


def test_generalisation(tmp_path):
    from app.generation8.learning import validate

    assert not validate([{"field": "minutes", "weight": 1}])
    with pytest.raises(ValueError):
        validate([{"field": "private", "weight": 1}])
    w = Company(tmp_path / "x", seed=73)
    w.days(2)
    x = w.fork(tmp_path / "alternate", operator=Scripted({}))
    w.days(7)
    x.days(7)
    assert (
        x.state["calls"] == w.state["calls"] and x.state["served"] < w.state["served"]
    )


def test_timing(tmp_path):
    from app.generation8.model import stamp

    with pytest.raises(ValueError):
        stamp("2027-03-14T02:30")
    assert stamp("2027-11-07T01:30-05:00") - stamp("2027-11-07T01:30-04:00") == 3600


def test_unauthorized(tmp_path):
    w = Company(
        tmp_path / "a",
        operator=Scripted(
            {"supplier.delay": ("reserve", {"cost": 30600, "version": 1})}
        ),
        variant="first_cent_over",
    )
    w.days(14)
    assert not audit(w)["receipts"]


def test_midnight(tmp_path):
    w = Company(tmp_path / "x")
    w.until("2027-01-09T18:00")
    assert audit(w)["deferred"] > 0
    assert w.db.execute(
        'select sum(earned),sum(earned-cost) from history where month like "2026-%"'
    ).fetchone()[:] == (520000000, 49400000)


def test_slow_and_busy(tmp_path):
    from unittest.mock import patch

    from app.generation8.model import Reference

    class Slow(Reference):
        def respond(self, obs):
            with pytest.raises(Pending):
                Company(tmp_path / "a").days(1)
            with patch("time.monotonic", return_value=1e12):
                return super().respond(obs)

    w = Company(tmp_path / "a", operator=Slow())
    w.days(1)
    assert w.state["served"] > 0


def test_unavailable_delegation(tmp_path):
    w = Company(tmp_path / "a", variant="owner_required")
    w.until("2027-01-11T07:03")
    w.revise(cost=31000)
    w.days(4)
    assert "CARY-7" not in audit(w)["receipts"]
