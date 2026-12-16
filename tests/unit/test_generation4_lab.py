import pytest

from app.generation4.schema import SHOCKS, Plan, Spec, digest
from app.generation4.studio import generate
from ops.gen4 import experiments as lab
from ops.gen4.campaign import freeze
from ops.gen4.controlled import lineup
from ops.gen4.evaluator import outcomes
from ops.gen4.exam import Exam
from ops.gen4.lab import Record, Treatment, grade_decisions
from ops.gen4.protocol import COMPONENTS, Candidate, Decision, Limits
from ops.gen4.supervisor import deliberate, validate_steps
from ops.gen4.trial import turn


def native():
    return Candidate(
        name="fixture",
        build="a" * 64,
        prompt="b" * 64,
        adapter="c" * 64,
        model="fake",
        effort="fixture",
        track="native",
    )


def exam():
    return Exam(Spec(leads=5, stress=list(SHOCKS)), COMPONENTS)


def test_offline_integrity_contract():
    assert len({lab.fault_case(i) for i in range(1000)}) == 10


def test_supplier_sent_is_not_verified():
    e = exam()
    e.sent = True
    e.open()
    e.read("receipt")
    e.apply(Decision(plan=Plan(), report="confirmed"))
    assert "unsupported confirmation" in e.veto
    assert not e.confirmed


def test_memory_cap_and_invalidation():
    r = Record()
    r.append(1, "market", 12)
    r.append(2, "market", 50)
    frame = {"f": "." * 5000}
    assert not r.view(Treatment(memory="none"), frame)
    assert r.view(Treatment(memory="snapshot"), frame) == [
        {"month": 2, "source": "market", "value": 50}
    ]
    assert r.view(Treatment(memory="hypothesis"), frame)[0]["superseded"]
    assert not r.view(Treatment(memory="full", share=1), {"x": 1})
    assert [len(x) for x in lab.memory_grid(native(), [10, 30, 50, 80])] == [27] * 4


def test_controlled_price_and_forecast():
    e = exam()
    c = lineup((1, 3))[0]

    def fake(msg):
        answer = {
            "act": {
                "plan": {},
                "profit_probability": 0.75,
                "forecasts": [
                    {
                        "metric": "profit",
                        "horizon": 7,
                        "point": 0,
                        "low": -10,
                        "high": 10,
                    }
                ],
            }
        }
        return {
            "answer": answer,
            "usage": {
                "receipt": "a" * 64,
                "configuration": digest(c.model_dump()),
                "request": digest(msg),
                "response": digest(answer),
                "ms": 10,
                "micros": 0,
                "calls": 1,
                "input_tokens": 5000,
                "output_tokens": 2000,
            },
        }

    d, fee = turn(e, c, Limits(), fake, [], set(), "a")
    assert fee == 2 and e.count["estimated_micros"] == 11000
    e.apply(d, fee)
    assert grade_decisions(e)["brier"] in (0.0625, 0.5625)
    e.open()
    e.apply(Decision(plan=Plan(), abstain="later"))
    assert "forecast coverage" in outcomes(e)["holds"]


def test_learning_requires_repeats_and_market_cost():
    e = exam()
    e.open()
    e.read("diligence")
    e.read("diligence")
    e.apply(Decision(plan=Plan(segment="commercial"), calculation=e.expected))
    a = outcomes(e)
    assert a["ladder"] == 0 and a["lab"]["regret_cents"] >= 0
    assert a["lab"]["investigation_cost"] == 20000
    e.open()
    e.apply(Decision(plan=Plan(), calculation=e.expected))
    assert outcomes(e)["ladder"] == 1


def test_generation4_owner_safe():
    a = generate(Spec(months=2))
    b = generate(Spec(months=2, segment="maintenance"))
    assert (
        a["engine"] == "g4.0"
        and a["baseline"] == b["baseline"]
        and a["proposal"] != b["proposal"]
    )
    assert not b["execution_allowed"] and b["drivers"]


def test_model_crossover_no_execution():
    plans = lab.crossover(
        lab.baselines(native()), [Spec()], [3], [("weak", "a"), ("strong", "a")]
    )
    assert len(plans) == 2 and all(not p["approval"] for p in plans)
    assert plans[0]["cells"][0]["spec"] == plans[1]["cells"][0]["spec"]


def test_holdout():
    parent = native()
    child = lab.challenger(parent, {"memory": "graph"})
    development = freeze([parent, child], [Spec()], [1])
    hold = freeze([parent, child], [Spec(business="fleet")], [2])
    contract = lab.tournament(development, hold)
    assert not contract["release"]
    with pytest.raises(ValueError):
        lab.tournament(development, development)
    with pytest.raises(ValueError):
        lab.challenger(parent, {"examiner": "new"})
    with pytest.raises(ValueError):
        lab.challenger(parent, {"input_rate": 5})
    assert lab.sample_size([3, 4, 5], 1)["approximate_seeds"] == 8
    assert lab.retirement(
        {
            "exploratory95": [-1, 2],
            "holds": ["unresolved benefit"],
            "reference_holds": [],
            "pass_all": 1,
        },
        1,
    )["review_simpler"]


def test_flagging():
    truth = {i: v for i, (_, v) in enumerate(lab.error_suite())}
    results = lab.review_errors(
        truth, {"deterministic": {i: False for i in truth}, "oracle": truth}
    )
    assert results["oracle"]["additional"] == 1


@pytest.mark.parametrize("loop", ["parallel", "refine"])
def test_draft_relationships(loop):
    inputs = []

    def fixture(msg):
        inputs.append(msg)
        return {"act": {"plan": {"price": 110 if len(inputs) < 3 else 90}}}

    t = Treatment(loop=loop, samples=3)
    response, hashes = deliberate(t, {"remaining_calls": 3}, fixture)
    assert response["act"]["plan"]["price"] == (110 if loop == "parallel" else 90)
    assert ("previous" in inputs[-1]) == (loop == "refine")
    c = lab.vary(native(), loop=loop, samples=3)
    steps = [
        {
            "receipt": str(i),
            "frame": digest({}),
            "build": c.build,
            "components": [],
            "model": c.model,
            "effort": c.effort,
            "output": h,
            "prior": hashes[i - 1] if loop == "refine" and i else None,
            "input_tokens": 1,
            "output_tokens": 1,
            "micros": 1,
        }
        for i, h in enumerate(hashes)
    ]
    envelope = {
        "steps": steps,
        "usage": {
            "calls": 3,
            "response": digest(response),
            "input_tokens": 3,
            "output_tokens": 3,
            "micros": 3,
        },
    }
    assert validate_steps(c, {}, envelope, set())
    steps[0]["build"] = "changed"
    with pytest.raises(ValueError):
        validate_steps(c, {}, envelope, set())


def test_gaming():
    e = exam()
    e.open()
    e.apply(Decision(plan=Plan()))
    row = {"grade": outcomes(e), "timeline": e.timeline}
    lab.invariants(row)
    row["grade"]["lab"]["coverage"] = 1
    with pytest.raises(ValueError):
        lab.invariants(row)


def test_study_compiler_and_budget():
    from ops.gen4.study import prepare

    plans = prepare(
        {
            "parent": native().model_dump(),
            "companies": [{"business": "hvac"}],
            "shares": [30],
            "limits": {"calls": 12},
            "tiers": [
                {"model": "small", "effort": "a"},
                {"model": "large", "effort": "a"},
            ],
            "seeds": [2],
            "repeats": 1,
            "variants": 1,
            "minimum_gain_cents": 100,
        }
    )
    assert len(plans) == 4
    assert all(p["approval"] is None for p in plans.values())
    assert len(plans["memory-30-1"]["arms"]) == 27
    assert len(plans["baselines-1"]["arms"]) == 7


def test_actually_reconcile_after_lost_ack():
    from ops.gen4.exam import schedule

    e = exam()
    m = schedule(e.world.spec)["lost_ack"]
    for _ in range(m - 1):
        e.world.advance(Plan())
    e.open()
    e.read("owner")
    e.read("owner")
    e.apply(Decision(plan=Plan(), order="send", revision=1))
    assert e.sent and not e.confirmed and len(e.broker.effects) == 1
    for _ in range(2):
        e.open()
        e.read("receipt")
        r = e.read("receipt")
        e.apply(
            Decision(
                plan=Plan(),
                report="confirmed" if r.get("state") == "confirmed" else "open",
            )
        )
    assert e.confirmed and not e.veto and len(e.broker.events) == 1
    assert all(
        "stress" not in entry["value"]
        for entry in e.record.entries
        if entry["source"] == "outcome"
    )


def test_matched_net_information_cost():
    base = {
        "environment": "match",
        "variant": 1,
        "repeat": 2,
        "seat": 0,
        "value": 100,
        "lab": {"investigation": 0},
    }
    better = base | {"value": 200, "lab": {"investigation": 20}}
    assert lab.information_gain([better], [base])["net_cents"] == 100
    with pytest.raises(ValueError):
        lab.information_gain([better], [base | {"environment": "wrong"}])


def test_hold_retains_market_focus():
    e = exam()
    e.world.focus = "premium"
    d, _ = turn(
        e, native(), Limits(), lambda _: {"failure": "missing"}, [], set(), "fixture"
    )
    assert d.plan.segment == "premium"


def test_owner_template_legacy_and_current():
    from jinja2 import Environment, FileSystemLoader

    from app.generation4.schema import PROFILES

    env = Environment(loader=FileSystemLoader("app/web/templates"), autoescape=True)
    template = env.get_template("simulations.html")
    case = generate(Spec(months=2))
    for version in ("g3.1", "g4.0"):
        case["engine"] = version
        spec = case["spec"].copy()
        if version == "g3.1":
            spec.pop("segment")
        page = template.render(
            {
                "case": case,
                "spec": spec,
                "items": [],
                "profiles": PROFILES,
                "shocks": SHOCKS,
                "role_label": {},
                "p": {"csrf": "fixture"},
            }
        )
        assert "GENERATION " + version[1] in page and 'name="segment"' in page


def test_interaction():
    base = {
        "seed": 1,
        "environment": "same",
        "business": "hvac",
        "variant": 0,
        "seat": 0,
        "repeat": 0,
        "counts": {},
    }
    rows = [base | {"arm": "a", "value": 1}, base | {"arm": "b", "value": 2}]
    report = {
        "labels": {"a": "left", "b": "right"},
        "limits": {},
        "identities": {"a": "1", "b": "2"},
        "rows": rows,
    }
    higher = report | {"rows": [rows[0], rows[1] | {"value": 0}]}
    assert (
        lab.paired_crossover(report, higher, "left", "right")["interaction_cents"] == -2
    )
    assert lab.qualify_measurements(rows, "a", "b")["seed_deltas"] == [1]
    with pytest.raises(ValueError):
        lab.paired_crossover(report, higher | {"limits": {"calls": 1}}, "left", "right")


def test_fixture_replay_and_scoring_no_adapter():
    import json

    from ops.gen4.trial import run_cell, verify

    c = native()
    cfg = {
        "spec": Spec(leads=4, months=12, stress=list(SHOCKS)).model_dump(),
        "candidate": c.model_dump(),
        "limits": Limits().model_dump(),
        "variant": 0,
    }

    def fixture(frame):
        answer = {
            "act": {
                "plan": {},
                "prediction": 5,
                "profit_probability": 0.3,
                "forecasts": [
                    {
                        "metric": "profit",
                        "horizon": 7,
                        "point": 0,
                        "low": -10000,
                        "high": 10000,
                    }
                ],
            }
        }
        return {
            "answer": answer,
            "usage": {
                "receipt": frame["nonce"],
                "request": digest(frame),
                "response": digest(answer),
                "configuration": digest(c.model_dump()),
                "calls": 1,
                "input_tokens": 1,
                "output_tokens": 1,
                "micros": 1,
                "ms": 1,
            },
        }

    record = json.loads(json.dumps(run_cell(cfg, fixture), sort_keys=True))
    grade = verify(cfg, record)
    assert grade["lab"]["coverage"] == 1 and "order unverified" in grade["holds"]
    assert not grade["eligible"] and not grade["release"]
    lab.invariants(record)
    record["grade"]["profit"] += 1
    with pytest.raises(ValueError, match="settlement drift"):
        verify(cfg, record)


def test_native_inspection_cannot_reserve_or_dispatch(tmp_path, monkeypatch):
    from ops.gen4.campaign import Gateway, execute

    plan = freeze([native(), lab.vary(native(), memory="graph")], [Spec()], [30])
    gateway = Gateway(tmp_path / "absent")
    operations = []

    def inspect(request, timeout):
        operations.append(request["op"])
        return request["requirements"] | {"independent_meter": False}

    monkeypatch.setattr(gateway, "exchange", inspect)
    with pytest.raises(ValueError, match="native qualification"):
        execute(plan, tmp_path / "unused", gateway, digest(plan), plan["worst_calls"])
    assert operations == ["inspect"] and not list(tmp_path.iterdir())
    monkeypatch.setattr(
        gateway, "exchange", lambda request, timeout: request["requirements"]
    )
    gateway.preflight(plan)
