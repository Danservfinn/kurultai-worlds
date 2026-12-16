import pytest

from app.generation5.calibration import History, backtest, example
from app.generation5.schema import Recipe
from ops.gen5.lab import Budget, Session
from ops.gen5.preflight import validate


def test_holdout_blindness_and_no_release():
    history = example()
    outcome = backtest(history)
    assert len(outcome["companies"]) == 6
    for c in outcome["companies"].values():
        assert len(c["months"]) == 12
        assert c["months"][0]["month"] == 49
        assert c["fit_through"] == 48
    assert not outcome["release"] and not outcome["empirically_validated"]
    changed = history.model_dump()
    changed["actuals"]["local"][48]["profit"] -= 99999
    result = backtest(History.model_validate(changed))
    a, b = (x["companies"]["local"] for x in (result, outcome))
    assert a["months"] == b["months"] and a["scores"] != b["scores"]
    assert a["offsets"] == b["offsets"]
    assert result["companies"]["saas"] == outcome["companies"]["saas"]


@pytest.mark.parametrize(
    "bad", ["duplicate", "extra", "short", "scope", "ex_post", "source"]
)
def test_invalid_history(bad):
    h = example().model_dump()
    local = h["actuals"]["local"]
    if bad == "duplicate":
        local[2]["month"] = 2
    if bad == "extra":
        local[2]["identifier"] = "excluded"
    if bad == "short":
        local.pop()
    if bad == "scope":
        del h["actuals"]["local"]
    if bad == "ex_post":
        h["forecasts"]["local"][55]["issued"] = 56
    if bad == "source":
        h["source"] = "live"
    with pytest.raises(ValueError):
        History.model_validate(h)


def test_controlled_client_rejects_bad_replies():
    s = Session(Recipe(portfolio="local"), "b" * 64, Budget())
    frame = s.frame()
    act = {"frame": frame["id"], "decision": {}}
    assert validate({"act": act}, frame)
    for bad in [
        {"read": "future"},
        {"act": act | {"frame": "a" * 64}},
        {"act": act | {"decision": {"policies": {"saas": {}}}}},
        {"act": act, "other": None},
    ]:
        with pytest.raises(ValueError):
            validate(bad, frame)
    assert s.world.m == 0
