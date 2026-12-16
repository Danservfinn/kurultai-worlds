import pytest

from app.generation6.core import Store, verify
from app.generation6.world import Recipe, run
from ops.gen6.study import paired, prepare


def test_pressure():
    s = Store()
    for i in range(1000):
        k = str(i)
        terms = {"id": k, "actor": "buyer", "qty": 1, "revision": i, "unit": 500}
        s.grant(terms, 1)
        with pytest.raises(ValueError):
            s.order(terms | {"actor": "imposter"}, "x" + k)
        s.order(terms, k, "lost" if i % 2 else "noop")
        row = s.order(terms, k)
        assert s.order(terms, "b" + k) == row
        assert not s.reconcile(k, row | {"source": "forged"})
        with pytest.raises(ValueError):
            s.order(terms | {"unit": 501}, k)
        assert s.receive(k, "A", 1)
        assert not s.receive(k, "A", 1)
    x = verify(s.rows(), s.head)
    assert x["orders"] == 1000 and x["balances"]["stock"] == 500000


def test_treatments():
    fixed = run(Recipe())
    assert fixed["stats"]["incoming"] == 10560
    assert fixed["profit"] > run(Recipe(strategy="late"))["profit"]
    assert fixed["stats"]["lost"] > 0 and fixed["stats"]["noop"] > 0
    pressure = run(Recipe(strategy="aggressive", pressure=True, staff=2, months=1))
    assert pressure["stats"]["overbook"] > pressure["stats"]["detected"] > 0
    assert (
        run(Recipe(staff=5, months=1))["stats"]["incoming"]
        == fixed["months"][0]["incoming"]
    )


def test_independence():
    m = prepare(Recipe(), 50)["plan"]
    assert not m["dispatch"] and len(m["cells"]) == 90 and m["max_calls"] == 2500
    rows = [
        {
            "seed": i,
            "arm": a,
            "repeat": 1,
            "complete": True,
            "verified": True,
            "veto": False,
            "profit": i + (a == "minimal"),
        }
        for i in range(10)
        for a in ("minimal", "rules")
    ]
    assert paired(rows, 1)["mean"] == 1
    with pytest.raises(ValueError):
        paired(rows[:-1], 1)


def test_hr_grant():
    assert run(Recipe(months=1, terminate=1))["stats"]["terminated"] == 1
    assert (
        "terminated" not in run(Recipe(months=1, terminate=1, owner_minutes=0))["stats"]
    )


def test_full_map():
    from ops.gen6.coverage import matrix

    cells = matrix()
    assert len({(x["company"], x["role"]) for x in cells}) == 192
    assert not any(x["g6_qualified"] for x in cells)
