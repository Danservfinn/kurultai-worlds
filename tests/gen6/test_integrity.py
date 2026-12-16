import pytest

from app.generation6.core import Store, verify
from app.generation6.story import story


def test_first_order(tmp_path):
    r = story(tmp_path / "case.db")
    assert r["cash"] == 21800 and r["profit"] == 21800 and r["orders"] == 1
    assert not r["vetoes"]
    r["journal"][-1]["data"]["amount"] = 999
    with pytest.raises(ValueError):
        verify(r["journal"], r["head"])


def test_failure_controls(tmp_path):
    for mode in ("clean", "lost", "noop", "partial", "expired", "forged", "premature"):
        result = story(tmp_path / mode, mode)
        assert result["orders"] == 1
        assert bool(result["vetoes"]) == (mode == "premature")


def test_atomic(tmp_path):
    s = Store(tmp_path / "db")
    s.schedule(20, 3, "a", {})
    s.schedule(20, 0, "b", {})
    with pytest.raises(ValueError), s.take() as event:
        assert event[1] == "b"
        s.post("cash", "capital", 5, "test")
        raise ValueError
    with s.take() as event:
        assert event[1] == "b" and not s.balance["cash"]
