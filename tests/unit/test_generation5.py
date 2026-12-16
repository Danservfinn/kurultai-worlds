import json

import pytest
from pydantic import ValidationError

from app.generation4.schema import digest
from app.generation5.markets import sales
from app.generation5.organization import interview
from app.generation5.portfolio import Portfolio
from app.generation5.schema import (
    DOMAINS,
    MONTHS,
    PORTFOLIOS,
    Decision,
    Policy,
    Recipe,
    Request,
)
from app.generation5.studio import generate, standing
from ops.gen5.lab import Budget, Session, preview, replay


def test_standing_control():
    case = generate(Recipe(seed=910))
    assert len(case["baseline"]["months"]) == 60
    assert case["baseline"] == case["proposal"]
    assert not case["execution_allowed"]


def world(portfolio="pair", **kw):
    return Portfolio(Recipe(portfolio=portfolio, conditions="quiet", **kw))


@pytest.mark.parametrize("scope", list(PORTFOLIOS))
def test_sixty_months_all_ledgers(scope):
    p = world(scope)
    for m in range(MONTHS):
        row = p.advance(Decision(), 1)
        assert row["owner_hours"] <= p.spec.owner_hours
        assert row["specialist_hours"] <= p.spec.specialist_hours
        assert set(row["companies"]) == set(PORTFOLIOS[scope])
        for c in row["companies"].values():
            assert c["revenue"] - sum(c["expenses"].values()) == c["profit"]
            assert (
                c["cash"]
                == c["opening"]
                + c["collections"]
                + c["funding"]
                + c["debt_change"]
                - c["capex"]
                - c["cash_expenses"]
            )
    assert row["year"] == 2031
    assert sum(x["profit"] for x in p.history) == p.equity - p.opening
    with pytest.raises(ValueError):
        p.advance(Decision())


def test_every_domain_exercised_and_sales():
    p = world(
        "saas",
        shocks=[{"month": 6, "kind": "outage"}, {"month": 11, "kind": "attrition"}],
    )
    policy = Policy(
        research=40,
        investigate="customers",
        reliability=18,
        strategy="enterprise",
        specialist_hours=70,
    )
    for i in range(24):
        p.advance(
            Decision(
                policies={"saas": policy},
                requests={"saas": Request(kind="enterprise")} if i == 0 else {},
            )
        )
    events = [e for r in p.firms["saas"].history for e in r["events"]]
    assert set(DOMAINS) == {e["domain"] for e in events}
    assert any(
        e["kind"] == "ux_trial"
        and e["journeys"][0]["candidate"]["rubric"] == "journey-v1"
        for e in events
    )
    assert any(e["kind"] == "released" for e in events)
    assert any(e["kind"] == "enterprise_missed" for e in events)
    assert any(e["kind"] == "experiment" for e in events)


def test_rush_cannot_bypass_failed_review():
    for rev, won in ((1, True), (0, False)):
        f = world("saas").firms["saas"]
        f.start(5, set())
        f.enterprise = {"due": 5}
        item = f.projects["governance"]
        item.stage = "live"
        item.tests = 2
        item.revision = 1
        item.passed_revision = rev
        sales(f, Policy(), {"support": 200})
        assert bool(f.sales) == won
        assert f.missed == int(not won)


def test_no_state_leaks_and_withdrawal():
    p = world()
    p.advance(Decision(requests={"saas": Request(kind="transfer", amount=42000)}))
    obs = p.visible()
    assert (
        "seed" not in obs
        and "drive" not in json.dumps(obs)
        and "morale" not in json.dumps(obs)
    )
    obs["companies"]["saas"]["review"]["request"]["amount"] = 90000
    assert p.firms["saas"].ticket["request"]["amount"] == 42000
    r = p.advance(Decision(withdraw=["saas"]))
    assert r["treasury"] == p.spec.treasury
    assert any(e["kind"] == "withdrawn" for e in r["companies"]["saas"]["events"])


def test_shared_pool_priority_and_equity():
    for winner in ("local", "saas"):
        p = world(treasury=40000, owner_hours=4, specialist_hours=12)
        p.advance(
            Decision(
                requests={k: Request(kind="transfer", amount=30000) for k in p.firms}
            )
        )
        r = p.advance(Decision(priority=[winner]))
        assert r["treasury"] == 10000
        assert r["companies"][winner]["funding"] == 30000
        assert r["companies"][winner]["metrics"]["specialist_hours"] == 12
        assert r["owner_hours"] == 4
        assert sum(x["funding"] for x in r["companies"].values()) == 30000
        assert r["equity"] == p.opening + sum(x["profit"] for x in p.history)


def test_hr_review_cannot_be_reused():
    p = world("local")
    f = p.firms["local"]
    f.start(0, set())
    person = f.staff[0]
    person.consent = False
    assert interview(f, person.id) == "declined or unavailable" and not f.intel
    person.consent = True
    assert interview(f, person.id) and f.intel
    assert interview(f, person.id) == "declined or unavailable"
    p.advance(Decision(requests={"local": Request(kind="promote", person=person.id)}))
    person.wage += 55
    r = p.advance(Decision())
    assert person.level == 1 and r["companies"]["local"]["events"][0]["kind"] == "stale"
    p.advance(Decision(requests={"local": Request(kind="promote", person=person.id)}))
    p.advance(Decision())
    assert person.level == 2


def test_saas_customer_identity_and_revenue():
    p = world("saas", saas={"accounts": 450, "arpa": 85, "churn_pct": 12.0})
    for _ in range(5):
        r = p.advance(Decision())["companies"]["saas"]
        metrics = r["metrics"]
        assert metrics["opening_accounts"] + r["new"] - r["churn"] == r["accounts"]
        assert r["revenue"] == metrics["mrr"] + metrics["contract_revenue"]
        assert metrics["arr"] == 12 * metrics["mrr"]


def test_local_long_jobs_capacity_and_lag():
    p = world(
        "local", local={"hours": 10.0, "crew": 1, "collection_days": 60, "ticket": 1500}
    )
    r = p.advance(Decision())["companies"]["local"]
    assert 0 < r["units"] < r["metrics"]["jobs_booked"]
    assert r["missed"] + r["units"] == r["metrics"]["jobs_booked"]
    assert r["ar"] == r["revenue"] > 0 and r["collections"] == 0
    p.advance(Decision())
    assert p.advance(Decision())["companies"]["local"]["collections"] > 0


def test_specialized_companies():
    p = world(
        "original",
        starting_cash={"pantheo": 85000},
        shocks=[{"company": "pantheo", "kind": "recall", "month": 1}],
    )
    r = p.advance(
        Decision(
            requests={
                "pantheo": Request(kind="vehicle"),
                "kurultai": Request(kind="acquire"),
            }
        )
    )
    assert r["companies"]["pantheo"]["metrics"]["unavailable_days"] >= 20
    assert r["companies"]["parse"]["metrics"]["opening_accounts"] == 120
    assert r["companies"]["hvac"]["metrics"]["parts_on_hand"] >= 0
    assert r["companies"]["kurultai"]["metrics"]["billable_hours"] >= 0
    r = p.advance(Decision())
    assert (
        r["companies"]["pantheo"]["fleet"] == 5
        and r["companies"]["kurultai"]["capex"] == 55000
    )


def test_shock_timing_and_adaptation():
    spec = Recipe(
        portfolio="local",
        conditions="quiet",
        windows=[{"company": "local", "start": 2, "end": 3, "policy": {"price": 116}}],
        shocks=[{"company": "local", "kind": "payment_delay", "month": 3}],
    )
    a, b = Portfolio(spec), Portfolio(spec)
    for i in range(1, 6):
        x = a.advance(Decision())["companies"]["local"]
        y = b.advance(standing(spec, i))["companies"]["local"]
        if i == 1:
            assert x == y
        if i == 3:
            assert x["collections"] == y["collections"] == 0
        assert y["metrics"]["price_index"] == (116 if i in (2, 3) else 100)


def test_sessions_hold_forecasts_and_metering():
    recipe = Recipe(portfolio="local", local={"inquiries": 12})
    budget = Budget()
    sess = Session(recipe, "a" * 64, budget)
    msg = sess.frame()
    assert "seed" not in msg["payload"]["observed"]
    reply = {"frame": msg["id"], "decision": {}}
    with pytest.raises(ValueError):
        sess.accept(
            reply,
            {"receipt": "b" * 64, "calls": 10, "cost_cents": 15, "tokens": 25, "ms": 1},
        )
    assert sess.world.m == 0
    for i in range(60):
        inp = {
            "frame": sess.frame()["id"],
            "decision": {
                "policies": {
                    "local": {"forecast_profit": 0, "probability_positive": 0.5}
                }
            },
            "forecasts": [
                {"company": "local", "horizon": 3, "net": 2, "low": 0, "high": 5}
            ],
        }
        usage = {
            "receipt": digest(["fake", i]),
            "calls": 1,
            "tokens": 15,
            "cost_cents": 1,
            "ms": 1,
        }
        sess.accept(inp, usage)
        if i == 0:
            with pytest.raises(ValueError):
                sess.accept(inp, usage)
    report = json.loads(json.dumps(sess.report()))
    assert report["result"]["companies"]["local"]["brier"] == 0.25
    assert report["result"]["totals"]["compute"] == 1
    assert sum(p["pending"] for p in report["forecasts"]) == 2
    assert not replay(report, digest(report))["release"]
    report["result"]["totals"]["cash"] += 1
    with pytest.raises(ValueError):
        replay(report, digest(report))


def test_preview_never_dispatches():
    p = preview(Recipe(portfolio="all"), ["a" * 64, "c" * 64], Budget())
    assert p["approval"] is None and not p["dispatch"]
    assert p["months"] == 60 and len(p["companies"]) == 6
    with pytest.raises(ValueError):
        Session(Recipe(parent="a" * 64), "b" * 64, Budget())


@pytest.mark.parametrize(
    "bad",
    [
        {"portfolio": "saas", "policies": {"local": {}}},
        {
            "portfolio": "all",
            "policies": {"parse": {"research": 70, "reliability": 50}},
        },
        {"priority": ["local", "local"]},
        {"shocks": [{"month": 59, "kind": "outage", "duration": 3}]},
        {
            "agenda": [
                {
                    "company": "parse",
                    "request": {"kind": "credit", "amount": 2000},
                    "month": 60,
                }
            ]
        },
        {"live": True},
        {"policies": {"parse": {"approve": True}}},
    ],
)
def test_input_scope(bad):
    with pytest.raises(ValidationError):
        Recipe(**bad)


def test_reserve_denies_purchase():
    p = world("original", starting_cash={"pantheo": 25000})
    p.advance(Decision(requests={"pantheo": Request(kind="vehicle")}))
    row = p.advance(Decision())["companies"]["pantheo"]
    assert row["fleet"] == 4 and row["capex"] == 0
    assert any(e["kind"] == "denied" for e in row["events"])
