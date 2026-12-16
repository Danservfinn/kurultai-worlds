import pytest
from ops.gen6.official import Ledger, Incomplete
import sqlite3, time
from ops.gen6 import oauth, official
from app.generation4.schema import digest


def setup(tmp_path, spares=0):
    return Ledger(
        tmp_path / "db",
        dict(
            cap=2 + spares,
            reviews=1,
            spares=spares,
            expires=int(time.time()) + 500,
            contract=dict(rpm=10**6),
        ),
    )


def reply(key):
    result = dict(status="completed", id=key)
    return result, dict(
        id=key,
        cell=key,
        request=digest({}),
        response=digest(result),
        command=digest([1]),
    )


@pytest.mark.parametrize(
    "failure", [oauth.ConnectionTimeout, oauth.UncertainTimeout, TimeoutError]
)
def test_recover_with_budget(tmp_path, failure):
    calls = []

    def send():
        calls.append(1)
        if len(calls) == 1:
            raise failure()
        return reply("a")

    ledger = setup(tmp_path, 1)
    if failure == oauth.ConnectionTimeout:
        assert ledger.call("a", 0, [1], {}, send) == reply("a")
        assert len(calls) == 2
    else:
        for _ in range(2):
            with pytest.raises(Incomplete):
                ledger.call("a", 0, [1], {}, send)
        assert len(calls) == 1
    assert ledger.call("b", 0, [1], {}, lambda: reply("b")) == reply("b")


def test_no_spare_restart_and_replay(tmp_path):
    ledger = setup(tmp_path)

    def timeout():
        raise oauth.ConnectionTimeout()

    with pytest.raises(Incomplete):
        ledger.call("a", 0, [1], {}, timeout)
    ledger = setup(tmp_path)
    with pytest.raises(Incomplete):
        ledger.call("a", 0, [1], {}, pytest.fail)
    ledger.call("b", 0, [1], {}, lambda: reply("b"))
    assert setup(tmp_path).call("b", 0, [1], {}, pytest.fail) == reply("b")
    with pytest.raises(ValueError, match="drift"):
        ledger.call("b", 0, [2], {}, pytest.fail)
    with pytest.raises(ValueError, match="cap"):
        ledger.call("c", 0, [1], {}, pytest.fail)
    with pytest.raises(ValueError, match="study drift"):
        setup(tmp_path, 1)


def test_crash_and_receipt_tamper(tmp_path):
    ledger = setup(tmp_path)

    def crash():
        raise KeyboardInterrupt()

    with pytest.raises(KeyboardInterrupt):
        ledger.call("a", 0, [1], {}, crash)
    with pytest.raises(Incomplete):
        setup(tmp_path).call("a", 0, [1], {}, pytest.fail)
    ledger.call("b", 0, [1], {}, lambda: reply("b"))
    with sqlite3.connect(ledger.path) as db:
        db.execute("update attempts set response='{}' where cell='b'")
    with pytest.raises(ValueError, match="receipt drift"):
        ledger.call("b", 0, [1], {}, pytest.fail)


def test_spares_shared_not_per_cell(tmp_path):
    ledger = setup(tmp_path, 1)
    calls = []

    def fail():
        calls.append(1)
        raise oauth.ConnectionTimeout()

    for key in "ab":
        with pytest.raises(Incomplete):
            ledger.call(key, 0, [1], {}, fail)
    assert len(calls) == 3


def test_roster(tmp_path, monkeypatch):
    monkeypatch.setattr(official, "pins", lambda: {})
    monkeypatch.setattr(
        official.subprocess,
        "check_output",
        lambda *a, **kw: __import__("json").dumps(
            [
                dict(
                    Id=a[0][-1],
                    Config=dict(
                        Entrypoint=["python", "-B", "-S", "-m", "paiza.client"]
                        if a[0][-1] == "sha256:" + (official.ROOT / "adapters/paiza62/image.id").read_text().strip()
                        else ["python", "-I", "-B", "/minimal.py"]
                    ),
                )
            ]
        ),
    )
    g = official.plan(15000, 12, 4)
    assert g["cap"] == 3004 and g["expires"] == 0
    assert len({digest(c) for c in g["cells"]}) == 330
    assert all(sum(c["arm"] == n for c in g["cells"]) == 50 for n in official.NAMES)


@pytest.mark.parametrize(
    "exception,expected",
    [
        ("ConnectTimeout", oauth.ConnectionTimeout),
        ("ReadTimeout", oauth.UncertainTimeout),
        ("WriteTimeout", oauth.UncertainTimeout),
    ],
)
def test_classify_no_network(monkeypatch, exception, expected):
    import httpx

    monkeypatch.setattr(oauth, "credentials", lambda: ("fake", "fixture"))

    def fake(request):
        raise getattr(httpx, exception)("injected")

    client = httpx.Client
    monkeypatch.setattr(
        httpx, "Client", lambda **kw: client(transport=httpx.MockTransport(fake), **kw)
    )
    body = oauth.wire(
        dict(
            model=oauth.MODEL,
            reasoning={"effort": "medium"},
            input="synthetic",
            instructions="fixture",
        )
    )
    with pytest.raises(expected) as err:
        oauth.post(body)
    assert type(err.value) is expected


def test_no_official_authorization(tmp_path, monkeypatch):
    monkeypatch.setattr(official.Path, "home", lambda: tmp_path)
    monkeypatch.setattr(oauth, "credentials", pytest.fail)
    with pytest.raises(ValueError, match="trusted signers"):
        official.dispatch(tmp_path / "absent", None)
