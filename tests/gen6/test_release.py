import pytest

from app.generation6.world import Recipe, run
from ops.gen6.audit import audit
from ops.gen6.runtime import Cell


def test_container(monkeypatch):
    seen = []
    monkeypatch.setattr("subprocess.Popen", lambda cmd, **kw: seen.extend(cmd))
    Cell("a" * 64)
    assert {
        "--network=none",
        "--read-only",
        "--pull=never",
        "--cap-drop=ALL",
        "--user=65534:65534",
    } <= set(seen)


def test_changed_forecast(tmp_path):
    db = tmp_path / "books"
    r = run(Recipe(months=1), path=db)
    audit(db, r["head"], r)
    r["months"][0]["profit"] += 1
    r["settlement"] -= 1
    with pytest.raises(ValueError):
        audit(db, r["head"], r)


def test_campaign(tmp_path):
    from ops.gen6.meter import Campaign
    from ops.gen6.runtime import Bridge

    path = tmp_path / "meter"
    a, b = [Campaign(path, calls=1, tokens=10, micro=170) for _ in range(2)]
    steps = iter(
        [
            ("infer_async", "aa"),
            ("act", {}),
            ("poll", None),
            ("act", {}),
            ("poll", None),
            ("act", {}),
        ]
    )
    packets = []

    def answer(p):
        packets.append(p)
        op, data = next(steps)
        if op == "poll":
            data = packets[1]["result"]["ticket"]
        return {"ack": p["ack"], "op": op, "data": data}

    bridge = Bridge(answer, campaign=a)
    for t in [1, 1, 2]:
        bridge.turn({"time": t})
    assert packets[3]["result"] == {"status": "pending"}
    assert packets[5]["result"] == {"fixture": "review"}
    assert b.reconcile("fixture", bridge.usage, 1) == 170
    with pytest.raises(ValueError):
        b.reserve("other", ["id", 1, ""], 3, 1)
    with pytest.raises(ValueError):
        a.reconcile("fixture", [], 1)


def test_executive_controls():
    from app.generation6.executive import impact, prepare, resolve
    from app.generation6.world import Choice

    for m in range(2, 34):
        case = prepare(m, "local")
        request = Choice(request_owner=True)
        blocked = resolve(case, request, True, 480, 100000)
        grant = resolve(case, request, False, 480, 100000)
        assert not blocked["authorized"] and not blocked["spend"]
        assert impact(blocked, 0.1) == case["record"]
        assert impact(blocked, 0.5) is None
        assert impact(grant, 0.1) is None and grant["spend"] == 20000


def test_exec_ledger(tmp_path):
    db = tmp_path / "exec"
    r = run(Recipe(company="saas", months=12, executive=True), path=db)
    assert len(r["leadership"]) == 32
    assert r["leadership"]["CEO"]["followed_up"]
    assert not r["leadership"]["Revenue"]["decision"]["authorized"]
    audit(db, r["head"], r)
    r["leadership"]["CEO"]["decision"]["spend"] = 0
    with pytest.raises(ValueError):
        audit(db, r["head"], r)


def test_price_binding():
    from ops.gen6.runtime import Bridge

    with pytest.raises(ValueError, match="price mismatch"):
        run(Recipe(price="B", months=1), Bridge(None))


def test_forecast_holdout():
    from ops.g6_portfolio import history

    rows = [
        {
            "month": i,
            "profit": 1,
            "cash": i,
            "revenue": 1,
            "owner_minutes": 0,
            "missed": 0,
            "forecast": 1,
        }
        for i in range(1, 61)
    ]
    _, pred = history(rows)
    rows[-1]["profit"] = 100000
    assert history(rows)[1] == pred
    rows[-1]["forecast"] = 100000
    with pytest.raises(ValueError):
        history(rows)


def test_examiner_rejects_relabeling(tmp_path):
    from app.generation4.schema import digest
    from app.generation6.core import pack
    from ops.gen6.qualification import examine
    from ops.gen6.study import prepare

    manifest = prepare(Recipe())
    seal = manifest["seal"]
    cell = manifest["plan"]["cells"][0]
    report = run(Recipe(months=1, company="kurultai"), path=tmp_path / "examiner.db")
    (tmp_path / "result.json").write_text(pack(report))
    witness = {
        "study": seal,
        "cell": digest(cell),
        "contract": digest({}),
        "report": digest(report),
        "head": report["head"],
    }
    with pytest.raises(ValueError, match="wrong horizon"):
        examine(manifest, seal, cell, tmp_path, witness, digest(witness), {})
