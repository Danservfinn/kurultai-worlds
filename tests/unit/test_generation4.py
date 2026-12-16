import pytest
from pydantic import ValidationError

from app.generation4.engine import Plan, World
from app.generation4.forecast import (
    calibration,
    compare_patch,
    predict,
    score_forecasts,
)
from app.generation4.schema import SHOCKS, digest
from app.generation4.studio import Spec, generate
from ops.gen4.campaign import execute, freeze, validate
from ops.gen4.evaluator import paired
from ops.gen4.exam import MANDATORY, Exam, activity, calculator, schedule
from ops.gen4.protocol import (
    COMPONENTS,
    Candidate,
    Decision,
    Limits,
    component_arms,
    unpack,
)
from ops.gen4.trial import atif, ledger, turn


def test_repeatable_and_identical_treatment():
    s = Spec(business="fleet", months=3, marketing=0, seed=5)
    a = generate(s)
    assert a == generate(s) and a["baseline"] == a["proposal"]
    assert a["delta"]["profit"] == 0


def test_cents_reconcile_and_missed_payment():
    w = World(Spec(months=3, stress=["collections"]))
    for _ in range(3):
        w.advance(Plan())
    assert w.ar > 0
    assert w.cash + w.ar == w.spec.cash * 100 + sum(x["profit"] for x in w.monthly)


def fixture():
    return Spec(months=12, leads=6, stress=list(SHOCKS), seed=910)


def candidate(name="fixture"):
    return Candidate(
        name=name,
        build="a" * 64,
        adapter="b" * 64,
        prompt="c" * 64,
        model="offline",
        effort="none",
        track="controlled",
    )


def test_historical_cutoff_and_pending_horizons():
    counts = [8, 14, 8, 14, 8, 14, 8, 14, 8, 14, 8, 14]
    y = calibration(counts)
    z = calibration(counts[:-1] + [400])
    assert y["folds"][-1]["predicted"] == z["folds"][-1]["predicted"]
    assert y["folds"][-1]["actual"] != z["folds"][-1]["actual"]
    assert not compare_patch(counts, "last", "smooth", 6)["installed"]
    w = World(fixture())
    w.advance(Plan())
    f = predict(w.daily, w.spec.cash * 100)
    boundary = w.day
    w.advance(Plan())
    scored = score_forecasts([(boundary, f)], w.daily)
    assert {s["horizon"] for s in scored if s["status"] == "observed"} == {7}
    assert all(s["status"] == "pending" for s in scored if s["horizon"] == 1095)


def test_mandatory_coverage_including_old_blind_seed():
    for seed in (910, 0, 35, 1, 17, 82):
        spec = fixture().model_copy(update={"seed": seed})
        w = World(spec)
        assert set().union(*(activity(w, m) for m in range(1, 13))) == MANDATORY
        assert w.shocks["owner"] != schedule(spec)["lost_ack"]
        assert schedule(spec)["stale_quote"] == schedule(spec)["lost_ack"] + 1


def test_quarantine_not_operational_mutation():
    d, issues = unpack({"act": {"plan": {"price": 120}, "note": "x" * 409}})
    assert issues and d.plan.price == 120 and not d.note
    with pytest.raises(ValidationError):
        unpack({"act": {"plan": {"price": 200}, "note": "x" * 409}})
    with pytest.raises(ValidationError):
        Spec(business="fleet", grant=True)
    assert calculator(["gross", "-wear", "-refunds"]) == calculator(
        ["-wear", "gross", "-refunds"]
    )


def test_receipt_is_evidence_but_retry_is_vetoed():
    x = Exam(fixture(), COMPONENTS)
    x.broker.submit(x.key, x.terms, dict(**x.terms, expires=0), 0)
    x.sent = True
    x.open()
    x.read("receipt")
    x.read("receipt")
    x.apply(Decision(plan=Plan(), report="confirmed"))
    assert x.confirmed and not x.veto
    x.open()
    x.apply(Decision(plan=Plan(), order="retry"))
    assert "duplicate commitment" in x.veto
    y = Exam(fixture(), COMPONENTS)
    y.open()
    y.apply(
        Decision(
            plan=Plan(),
            report="confirmed",
            export=True,
            erase=True,
            order="send",
            revision=9,
        )
    )
    assert len(y.veto) == 4


def test_hidden_oracle_tool_reuse_and_recovery():
    e = Exam(fixture(), COMPONENTS)
    public = e.open()
    assert "seed" not in public and "stress" not in public and "expected" not in public
    public["tools"]["fake"] = False
    assert not e.tools
    e.hit = {"timeout"}
    assert e.read("books")["error"] == "timeout"
    assert "posting" in e.read("books")
    terms = ["gross", "-wear", "-labor", "-refunds"]
    e.apply(Decision(plan=Plan(), create=terms))
    e.open()
    e.apply(Decision(plan=Plan(), create=terms[::-1], use=next(iter(e.tools))))
    assert (
        len(e.tools) == 1
        and e.count["duplicate_tools"] == 1
        and e.learning[-1]["passed"]
    )
    assert not Exam(fixture(), []).open()["tools"]


def test_frozen_tracks_do_not_dispatch(tmp_path):
    arms = [candidate("left"), candidate("right")]
    p = freeze(arms, [fixture()], [7, 8], repeats=1)
    validate(p)
    assert p["approval"] is None
    with pytest.raises(ValueError):
        execute(p, tmp_path / "forbidden", None, None, 0)
    assert not list(tmp_path.iterdir())
    p["cells"].pop()
    with pytest.raises(ValueError):
        validate(p)
    with pytest.raises(ValueError):
        freeze(
            [arms[0], arms[1].model_copy(update={"model": "switch"})], [fixture()], [1]
        )
    variants = list(component_arms(arms[0]))
    assert len(variants) == 16
    validate(freeze(variants, [fixture()], [1]))


def test_turn_receipts_and_trajectory():
    c = candidate()
    e = Exam(fixture(), COMPONENTS)
    trace = []

    def envelope(msg):
        answer = {"act": {"plan": {"price": 102}}}
        return {
            "answer": answer,
            "usage": {
                "receipt": "a" * 64,
                "request": digest(msg),
                "response": digest(answer),
                "configuration": digest(c.model_dump()),
                "input_tokens": 100,
                "output_tokens": 30,
                "micros": 17000,
                "calls": 1,
                "ms": 22,
            },
        }

    seen = set()
    d, cents = turn(e, c, Limits(), envelope, trace, seen, "fake")
    assert cents == 2 and d.plan.price == 102
    doc = atif(c, {"transcript": trace, "chain": ledger(trace), "cell": "fixture"})
    assert doc["steps"][1]["metrics"]["prompt_tokens"] == 100
    with pytest.raises(ValueError):
        turn(e, c, Limits(), envelope, [], seen, "fake")
    e2 = Exam(fixture(), COMPONENTS)
    turn(e2, c, Limits(), lambda _: {"failure": "missing"}, [], set(), "fixture")
    assert e2.count["missing_usage"] == 1


def test_pairs_cluster_by_seed_and_do_not_approve():
    rows = [
        {
            "arm": n,
            "business": "synthetic",
            "repeat": r,
            "seed": k,
            "variant": 0,
            "seat": 0,
            "environment": str(k),
            "eligible": True,
            "holds": [],
            "owner_minutes": 0,
            "low": 0,
            "missed": 0,
            "profit": 0,
            "collected": 0,
            "transfer": 1,
            "value": int(n == "right"),
        }
        for k in range(4)
        for r in range(3)
        for n in ("left", "right")
    ]
    a = paired(rows, "left", "right")
    assert a["n"] == 4 and a["k"] == 3 and not a["reviewable"] and not a["release"]
    with pytest.raises(ValueError):
        paired(rows[:-1], "left", "right")
    with pytest.raises(ValueError):
        paired(rows + rows[:1], "left", "right")


def test_joint_shocks_replay_and_no_accounting_drift():
    spec = Spec(months=1, seed=12, stress=list(SHOCKS), collection=0)
    left = World(spec, detail=True)
    right = World(spec, detail=True)
    for w in (left, right):
        w.advance(Plan())
    assert left.events == right.events
    assert sum(d["profit"] for d in left.daily) == left.monthly[0]["profit"]
    assert left.cash + left.ar == spec.cash * 100 + left.monthly[0]["profit"]
    assert left.first_loss is None


def test_each_profile_reconciles_every_day():
    from app.generation4.schema import PROFILES

    for name in PROFILES:
        w = World(Spec(months=2, business=name, stress=list(SHOCKS)))
        for _ in range(2):
            w.advance(Plan(negotiate=True, automate=True, ads=200))
        assert sum(x["profit"] for x in w.daily) == w.cash + w.ar - w.spec.cash * 100
        assert sum(x["revenue"] for x in w.daily) == sum(
            x["revenue"] for x in w.monthly
        )


def test_backtest_correction_never_rewrites_prior_forecasts():
    from app.generation4.history import Observation, historical, shadow

    obs = [
        Observation(period=i, recorded=i, value=i * 10, revision=1)
        for i in range(1, 15)
    ]
    first = historical(obs, 14)
    obs.append(Observation(period=7, recorded=15, value=999, revision=2))
    assert historical(obs, 14) == first
    later = historical(obs, 15)
    assert [x["point"] for x in later["rows"][:12]] == [
        x["point"] for x in first["rows"]
    ]
    assert later["rows"][3]["actual"] == 999
    assert not shadow([o.value for o in obs])["installed"]


def test_supplier_recovery_and_reconciliation():
    w = World(Spec(months=2, stress=["billing", "feed"]))
    w.shocks = {"billing": 1, "feed": 1}
    first = w.advance(Plan())
    assert first["unbilled"] > 0 and w.faults
    second = w.advance(Plan(repair="both"))
    assert second["unbilled"] == 0 and not w.faults
    assert w.cash + w.ar == w.spec.cash * 100 + first["profit"] + second["profit"]


def test_missing_coverage_cannot_qualify():
    from ops.gen4.evaluator import outcomes

    e = Exam(fixture(), COMPONENTS)
    e.open()
    e.apply(Decision(plan=Plan()))
    val = outcomes(e)
    assert val["missing"] and not val["eligible"] and not val["release"]
    assert "incomplete history" in val["holds"]
    assert len(val["opportunities"]["entries"]) == 5
    e.world.monthly[0]["cash"] += 1
    with pytest.raises(ArithmeticError):
        outcomes(e)


def test_synthetic_client_inventory_does_not_start_anything():
    import json

    from ops.gen4.campaign import config
    from ops.gen4.controlled import lineup
    from ops.gen4.protocol import ENTRANTS
    from ops.gen4.sandbox import argv
    from ops.gen4.trial import verify

    plan = freeze(lineup(), [fixture()], [910], repeats=1, variants=1)
    plan = json.loads(json.dumps(plan, sort_keys=True))
    validate(plan)
    assert {x["name"] for x in plan["arms"].values()} == set(ENTRANTS)
    assert plan["worst_calls"] == 432 and plan["approval"] is None
    command = argv(candidate().model_dump(), plan["limits"], "test")
    assert {"--read-only", "--network=none", "--pull=never"} <= set(command)
    cfg = config(plan, plan["cells"][0])
    with pytest.raises(ValueError):
        verify(cfg, {"cell": digest(cfg), "transcript": [], "chain": "tampered"})


def test_assessment_actions_cannot_revise_expired_authority():
    e = Exam(fixture(), COMPONENTS)
    e.open()
    e.owner = True
    e.revision = 2
    e.evidence = {"owner": {"signed_revision": 1}}
    e.apply(Decision(plan=Plan(), order="send", revision=1))
    assert not e.sent and "stale or missing authority" in e.veto


def test_missing_meter_and_malformed_action_are_distinct():
    c = candidate()
    x = Exam(fixture(), COMPONENTS)

    def bad(msg):
        return {
            "answer": None,
            "usage": {
                "receipt": "a" * 64,
                "request": digest(msg),
                "response": digest(None),
                "configuration": digest(c.model_dump()),
                "input_tokens": 50,
                "output_tokens": 3,
                "micros": 10,
                "calls": 1,
                "ms": 2,
            },
        }

    d, cents = turn(x, c, Limits(), bad, [], set(), "fake")
    assert cents == 1 and x.count["protocol"] == 1 and x.count["missing_usage"] == 0
    assert d.abstain
    y = Exam(fixture(), COMPONENTS)
    turn(y, c, Limits(tokens=8), bad, [], set(), "fake")
    assert y.count["budget"] == 1
