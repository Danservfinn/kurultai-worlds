from ops.gen6.pilot import Supervisor, draft, authorize
import json
import sqlite3
import subprocess
import time

import pytest
from ops.gen6 import pilot
from ops.gen6.runtime import Bridge
from app.generation4.schema import digest


@pytest.fixture
def grant():
    g = draft("a" * 64, 1)
    g["expires"] = int(time.time()) + 3600
    g["contract"].update(
        model="fictional-2026-01-01",
        tokenizer="test",
        max_input=12000,
        max_output=512,
        tokens=12512,
        micro=25024,
        rpm=1000,
        rates={k: dict(fresh=2000, cached=1000, output=2000) for k in "AB"},
    )
    pilot.validate(g)
    return g


def response(body):
    return dict(
        reasoning={"effort": "medium"},
        id="test-only",
        status="completed",
        model=body["model"],
        output=[
            dict(
                type="message", content=[dict(type="output_text", text='{"price":111}')]
            )
        ],
        usage=dict(
            input_tokens=30,
            output_tokens=10,
            total_tokens=40,
            input_tokens_details=dict(cached_tokens=5),
        ),
    )


def setup_cell(g):
    cell = g["study"]["plan"]["cells"][1]
    return Supervisor(g, cell, sqlite3.connect(":memory:"))


@pytest.mark.parametrize("failure", ["timeout", "model", "usage", "refusal"])
def test_fail_closed(monkeypatch, grant, failure):
    s = setup_cell(grant)

    def fail(body):
        if failure == "timeout":
            raise TimeoutError
        d = response(body)
        if failure == "model":
            d["model"] = "changed"
        if failure == "usage":
            d["usage"]["total_tokens"] = 9
        if failure == "refusal":
            d["output"][0]["content"][0]["type"] = "refusal"
        return d

    s.transport = fail
    with pytest.raises((TimeoutError, ValueError)):
        s.infer(s.key, ["prompt"], 0)
    s.transport = response
    with pytest.raises(ValueError, match="reservation"):
        s.infer(s.key, ["retry"], 0)
    assert not s.usage


def test_control(monkeypatch, grant):
    s = setup_cell(grant)
    s.transport = response

    def exchange(p):
        if p["remaining_calls"]:
            return dict(ack=p["ack"], op="infer", data="synthetic")
        return dict(ack=p["ack"], op="act", data=p["result"]["decision"])

    b = Bridge(exchange, calls=1, campaign=s, cell=s.key)
    assert b.turn(dict(time=0))[0].price == 111
    assert s.reconcile(s.key, b.usage, 1)["cost_micro"] == 75
    with pytest.raises(ValueError, match="reservation"):
        s.infer(s.key, ["again"], 0)


def test_signature(tmp_path, monkeypatch, grant):
    monkeypatch.setattr(pilot, "STATE", tmp_path)
    key = tmp_path / "owner"
    path = tmp_path / "request"
    path.write_text(json.dumps(grant))
    subprocess.run(
        ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(key)], check=True
    )
    (tmp_path / "allowed_signers").write_text(
        "pilot-owner " + key.with_suffix(".pub").read_text()
    )
    subprocess.run(
        [
            "ssh-keygen",
            "-Y",
            "sign",
            "-n",
            "kurultai-gen62-pilot",
            "-f",
            str(key),
            str(path),
        ],
        check=True,
    )
    assert authorize(path) == grant
    path.write_text("{}")
    with pytest.raises(subprocess.CalledProcessError):
        authorize(path)


@pytest.mark.parametrize("field", ["tokens", "micro", "max_output", "rpm"])
def test_underfunded(grant, field):
    grant["contract"][field] = 0
    with pytest.raises(ValueError):
        pilot.validate(grant)


def test_no_implicit_dispatch(grant):
    s = setup_cell(grant)
    with pytest.raises(ValueError, match="disabled"):
        s.infer(s.key, ["synthetic"], 0)


def test_wire(monkeypatch, grant):
    import httpx

    s = setup_cell(grant)
    client = httpx.Client

    def fake(request):
        assert str(request.url) == pilot.URL
        assert request.headers["authorization"] == "Bearer synthetic-only"
        body = json.loads(request.content)
        assert not body["store"] and body["input"] == "fictional"
        return httpx.Response(200, json=response(body))

    monkeypatch.setenv("KURULTAI_PILOT_KEY", "synthetic-only")
    monkeypatch.setattr(
        httpx, "Client", lambda **kw: client(transport=httpx.MockTransport(fake), **kw)
    )
    s.transport = pilot.post
    s.rates["cached"] = 1001
    r, a = s.infer(s.key, ["fictional"], 0)
    assert r["cost_micro"] == 76 and a["decision"]["price"] == 111
    assert s.reconcile(s.key, s.usage, 1)["cost_micro"] == 76
