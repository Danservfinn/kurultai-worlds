import pytest

from app.generation6.world import Recipe, run
from ops.gen6.audit import audit


def test_audit(tmp_path):
    db = tmp_path / "db"
    r = run(Recipe(months=1), path=db)
    assert audit(db, r["head"], r)["verified"]
    with pytest.raises(ValueError):
        audit(db, r["head"], r | {"profit": 1})
    with pytest.raises(ValueError):
        audit(db, "0" * 64, r)


def test_price_and_usage_receipt():
    from app.generation4.schema import digest
    from ops.gen6.qualification import match_receipts

    steps = [{"request": 1, "response": 2}]
    evidence = [
        {
            "request": digest(1),
            "response": digest(2),
            "model": "synthetic",
            "build": "test",
            "cell": "abc",
            "id": "one",
            "fresh": 3,
            "cached": 1,
            "output": 5,
            "cost_micro": 116,
            "status": "completed",
            "tokenizer": "fixture",
        }
    ]
    args = {
        "rates": {"fresh": 5, "cached": 1, "output": 20},
        "model": "synthetic",
        "build": "test",
        "cell": "abc",
        "cap": 3,
    }
    assert (
        match_receipts(steps, evidence, digest(evidence), **args)["cost_micro"] == 116
    )
    with pytest.raises(ValueError):
        match_receipts(steps, evidence, "0" * 64, **args)
    with pytest.raises(ValueError):
        match_receipts(steps * 2, evidence * 2, digest(evidence * 2), **args)


def test_pilot_coverage():
    from app.generation4.schema import digest
    from ops.gen6.qualification import evaluate
    from ops.gen6.study import prepare

    manifest = prepare(Recipe())
    seal = manifest["seal"]
    data = {
        digest(cell): {
            "seal": seal,
            "cell": digest(cell),
            "evidence": digest(cell),
            "profit": 0,
            "verified": True,
            "complete": True,
            "veto": False,
            "survived": True,
        }
        for cell in manifest["plan"]["cells"]
    }
    obj = evaluate(manifest, seal, data, 1)
    assert not obj["ranking"] and obj["blocks"]["A-low"]["paired"]["n"] == 10
    data[next(iter(data))]["veto"] = True
    assert "paired" not in evaluate(manifest, seal, data, 1)["blocks"]["A-low"]
    data.popitem()
    with pytest.raises(ValueError):
        evaluate(manifest, seal, data, 1)


def test_metered_journal_survives_reopen(tmp_path):
    from ops.gen6.runtime import Bridge

    def exchange(packet):
        if packet["remaining_calls"]:
            return dict(ack=packet["ack"], op="infer", data="fixture")
        return dict(ack=packet["ack"], op="act", data={})

    db = tmp_path / "metered.db"
    client = Bridge(exchange, calls=1)
    report = run(Recipe(months=1), client, path=db, replay=True)
    assert len(client.usage) == 1
    assert audit(db, report["head"], report)["verified"]
