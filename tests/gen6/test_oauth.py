import json
import time
import pytest
import httpx
from ops.gen6 import oauth, pilot


def test_draft():
    g = pilot.draft("a" * 64, 1, "oauth")
    assert g["endpoint"] == oauth.URL and g["contract"]["model"] == "gpt-6.3-astra"
    assert g["effort"] == "medium" and g["study"]["plan"]["dispatch"] is False
    assert not g["expires"]


def test_login(monkeypatch, tmp_path):
    import base64

    path = tmp_path / "fake"
    monkeypatch.setattr(oauth, "AUTH", path)
    monkeypatch.setenv("KURULTAI_PILOT_KEY", "unused")
    for expires in (0, time.time() + 3600):
        claims = {
            "exp": expires,
            "https://api.openai.com/auth": {"chatgpt_account_id": "synthetic"},
        }
        token = (
            "fake."
            + base64.urlsafe_b64encode(json.dumps(claims).encode()).decode()
            + ".fake"
        )
        path.write_text(
            json.dumps(dict(auth_mode="chatgpt", tokens=dict(access_token=token)))
        )
        if not expires:
            with pytest.raises(ValueError, match="No API key"):
                oauth.credentials()
        else:
            assert oauth.credentials() == (token, "synthetic")


@pytest.mark.parametrize(
    "case",
    [
        "ok",
        "untyped",
        "generic",
        "json",
        "html",
        "after_done",
        "json_wrong",
        "redirect",
        "missing",
        "duplicate",
        "effort",
        "model",
        "truncated",
    ],
)
def test_reserved_stream(monkeypatch, case):
    import sqlite3
    from app.generation4.schema import digest

    g = pilot.draft("b" * 64, 1, "oauth")
    g["expires"] = int(time.time()) + 600
    g["contract"].update(
        tokenizer="test",
        max_input=12000,
        max_output=512,
        tokens=12512,
        micro=25024,
        rpm=1000,
        rates={k: dict(fresh=2000, cached=1000, output=2000) for k in "AB"},
    )
    pilot.validate(g)
    cell = g["study"]["plan"]["cells"][1]
    s = pilot.Supervisor(g, cell, sqlite3.connect(":memory:"), oauth.post)
    monkeypatch.setattr(oauth, "credentials", lambda: ("test-only", "fake"))
    client = httpx.Client
    calls = []

    def mock(req):
        calls.append(json.loads(req.content))
        assert req.headers["authorization"] == "Bearer test-only"
        assert str(req.url) == oauth.URL and req.headers["chatgpt-account-id"] == "fake"
        assert calls[0]["stream"] and not calls[0]["store"] and "tools" not in calls[0]
        if case == "redirect":
            return httpx.Response(307, headers={"Location": "https://example.invalid"})
        message = dict(
            type="message", content=[dict(type="output_text", text='{"price":112}')]
        )
        result = dict(
            id="fixture",
            status="completed",
            model="other" if case == "model" else oauth.MODEL,
            reasoning=dict(effort="high" if case == "effort" else "medium"),
            output=[],
            usage=dict(
                input_tokens=30,
                output_tokens=10,
                total_tokens=40,
                input_tokens_details=dict(cached_tokens=5),
            ),
        )
        if case == "missing":
            del result["reasoning"]
        event = (
            "data: "
            + json.dumps(dict(type="response.completed", response=result))
            + "\n\n"
        )
        text = (
            "data: "
            + json.dumps(dict(type="response.output_item.done", item=message))
            + "\n\n"
        )
        text += event * ({"truncated": 0, "duplicate": 2}.get(case, 1))
        if case == "untyped":
            return httpx.Response(200, content=text.encode())
        if case == "generic":
            return httpx.Response(200, text=text)
        if case in ("json", "json_wrong"):
            return httpx.Response(
                200,
                json=result
                | dict(
                    output=[message],
                    model="other" if case == "json_wrong" else oauth.MODEL,
                ),
            )
        if case == "html":
            text = "<html>denied</html>\n" + text
        if case == "after_done":
            text += "data: [DONE]\n\n" + event
        return httpx.Response(
            200, text=text, headers={"Content-Type": "text/event-stream"}
        )

    monkeypatch.setattr(
        httpx, "Client", lambda **kw: client(transport=httpx.MockTransport(mock), **kw)
    )
    if case in ("ok", "untyped", "generic", "json"):
        receipt, answer = s.infer(s.key, ["fictional"], 0)
        assert (
            receipt["request"] == digest(calls[0])
            and answer["decision"]["price"] == 112
        )
        assert s.reconcile(s.key, s.usage, 1)["cost_micro"] == 75
        assert "test-only" not in json.dumps(s.steps)
    else:
        with pytest.raises(ValueError, match="No retry") as failure:
            s.infer(s.key, ["fictional"], 0)
        assert "test-only" not in str(failure.value)
        if case == "redirect":
            assert "HTTP 307" in str(failure.value)
        else:
            assert "stream validation" in str(failure.value)
        with pytest.raises(ValueError, match="reservation"):
            s.infer(s.key, ["retry"], 0)
    assert len(calls) == 1
