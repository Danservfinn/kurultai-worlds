from kurultai_worlds.continuous import Company


def test_delay(tmp_path):
    w = Company(tmp_path / "world")
    w.until("2027-01-14T13:59:59")
    assert w.state["visit"] and not w.state.get("task")
    w.until("2027-01-14T14:00:00")
    assert w.state["task"] == "PO6700"


def test_checkpoint(tmp_path):
    w = Company(tmp_path / "active")
    w.days(1095)
    assert w.state["day"] == 1095
    original = w.state.copy()
    f = Company(tmp_path / "active.day365")
    assert f.state["day"] == 365
    f.days(366)
    assert f.state["day"] == 730
    w.reload()
    assert w.state == original
