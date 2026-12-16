"""Host-only Codex OAuth transport for a reserved synthetic decision."""

import base64
import json
from pathlib import Path
import time
import httpx
from app.generation6.core import need

URL = "https://chatgpt.com/backend-api/codex/responses"
MODEL = "gpt-6.3-astra"
AUTH = Path.home() / ".codex" / "auth.json"


def credentials():
    try:
        record = json.loads(AUTH.read_bytes())
        need(record.get("auth_mode") == "chatgpt", "login")
        tokens = record["tokens"]
        token = tokens["access_token"]
        segment = token.split(".")[1]
        claims = json.loads(
            base64.urlsafe_b64decode(segment + "=" * (-len(segment) % 4))
        )
        account = claims["https://api.openai.com/auth"]["chatgpt_account_id"]
        need(
            account
            and tokens.get("account_id", account) == account
            and claims["exp"] > time.time() + 90,
            "expired or mismatched login",
        )
        return token, account
    except Exception:
        raise ValueError(
            "Valid local ChatGPT OAuth login required. No API key fallback."
        ) from None


def wire(body):
    need(
        body["model"] == MODEL and body["reasoning"] == {"effort": "medium"},
        "OAuth route",
    )
    return dict(
        model=MODEL,
        stream=True,
        store=False,
        reasoning=body["reasoning"],
        instructions=body["instructions"],
        input=[
            dict(role="user", content=[dict(type="input_text", text=body["input"])])
        ],
    )


def completed(lines):
    result = None
    messages = []
    ended = False
    for line in lines:
        if not line.strip() or line.startswith(":"):
            continue
        need(not ended, "data after stream end")
        if line.startswith(("event:", "id:", "retry:")):
            continue
        need(line.startswith("data:"), "invalid stream framing")
        raw = line[5:].strip()
        if raw == "[DONE]":
            ended = True
            continue
        event = json.loads(raw)
        kind = event["type"]
        need(
            result is None
            and kind not in ("error", "response.failed", "response.incomplete"),
            "bad stream",
        )
        if kind == "response.output_item.done" and event["item"]["type"] == "message":
            messages.append(event["item"])
        if kind == "response.completed":
            result = event["response"]
    need(
        result
        and result["model"] == MODEL
        and result["status"] == "completed"
        and result.get("reasoning", {}).get("effort") == "medium",
        "unverified Astra Medium response",
    )
    output = [x for x in result.get("output", []) if x["type"] == "message"]
    if output and messages:
        need(output == messages, "inconsistent response")
    return {k: result[k] for k in ("id", "model", "reasoning", "usage", "status")} | {
        "output": output or messages
    }


class ConnectionTimeout(TimeoutError):
    """No provider connection established."""


class UncertainTimeout(TimeoutError):
    """The provider may have received this request."""


def post(body):
    need(
        body["model"] == MODEL
        and body["reasoning"] == {"effort": "medium"}
        and body["store"] is False
        and body["stream"] is True
        and set(body)
        == {"model", "stream", "store", "reasoning", "instructions", "input"},
        "OAuth wire drift",
    )
    token, account = credentials()
    headers = {
        "Authorization": "Bearer " + token,
        "chatgpt-account-id": account,
        "OpenAI-Beta": "responses=experimental",
        "Accept": "text/event-stream",
        "originator": "kurultai",
    }
    stage = "connection"
    try:
        with httpx.Client(
            trust_env=False, timeout=60, follow_redirects=False
        ) as client:
            with client.stream("POST", URL, json=body, headers=headers) as response:
                stage = f"HTTP {response.status_code} headers"
                need(response.status_code == 200, "OAuth rejected")
                mime = (
                    response.headers.get("content-type", "")
                    .partition(";")[0]
                    .strip()
                    .lower()
                )
                if mime not in (
                    "application/json",
                    "text/event-stream",
                    "text/plain",
                    "application/octet-stream",
                ):
                    mime = "other" if mime else "absent"
                stage = f"HTTP 200 stream read ({mime})"
                start = time.monotonic()
                data = bytearray()
                for chunk in response.iter_bytes():
                    need(
                        time.monotonic() - start < 60
                        and len(data) + len(chunk) <= 4194304,
                        "stream limit",
                    )
                    data.extend(chunk)
                stage = f"HTTP 200 stream validation ({mime})"
                text = data.decode("utf-8-sig").strip()
                if text.startswith("{"):
                    obj = json.loads(text)
                    if "type" not in obj:
                        obj = {"type": "response.completed", "response": obj}
                    need(obj["type"] == "response.completed", "invalid JSON envelope")
                    return completed(["data: " + json.dumps(obj)])
                return completed(text.splitlines())
    except httpx.ConnectTimeout:
        raise ConnectionTimeout("connection timeout, reservation retained") from None
    except httpx.TimeoutException:
        raise UncertainTimeout("ambiguous transport timeout, no retry") from None
    except Exception as exc:
        category = (
            type(exc).__name__
            if isinstance(exc, httpx.HTTPError)
            else "invalid response"
        )
        raise ValueError(
            f"OAuth response unverified ({stage}, {category}). Reservation retained. No retry."
        ) from None
