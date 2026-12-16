"""Exercise pinned clients using only local fixture responses. Never start a campaign."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from app.generation4.schema import Spec, digest

from . import controlled
from .exam import Exam
from .protocol import Limits, Usage
from .trial import packet, require


def probe(root, name, read):
    c = next(a for a in controlled.lineup() if a.name == name)
    e = Exam(Spec(), c.components)
    frame = packet(
        c,
        Limits(),
        e,
        e.open(),
        [],
        {"ms": 60000, "tokens": 48000, "calls": 6, "micros": 2000000},
        digest([name, read]),
    )
    expected = (
        {"read": "books"}
        if read
        else {
            "act": {
                "plan": {"price": 103},
                "prediction": 125,
                "profit_probability": 0.7,
            }
        }
    )
    calls = []

    def fake(args, **kw):
        require(str(args[1]) == str(root / "gateway.mjs"), "unexpected command")
        calls.append(1)
        answer = expected
        if name in ("Core", "CoreZero"):
            answer = {
                "source": "function main(core,input){return JSON.stringify("
                + json.dumps(expected)
                + ");}"
            }
        elif name == "Core2" and not read:
            answer = {"plans": [{"net_cents": 12, "act": expected["act"]}]}
        slot = Path(kw["env"]["TRIAL_SLOT"])
        require(
            json.loads(slot.read_bytes())["request"]
            == hashlib.sha256(kw["input"].encode()).hexdigest(),
            "slot mismatch",
        )
        fixture = {
            "type": "response.completed",
            "response": {
                "status": "completed",
                "id": frame["nonce"],
                "model": c.model,
                "reasoning": {"effort": c.effort},
                "usage": {"input_tokens": 12, "output_tokens": 3, "total_tokens": 15},
            },
        }
        # Fixed fixture branch exits before any credential import. No inherited environment or slot.
        parsed = subprocess.run(
            [args[0], str(root / "gateway.mjs"), "--fixture"],
            env={"PATH": os.defpath},
            input="data: " + json.dumps(fixture) + "\n",
            text=True,
            capture_output=True,
            timeout=5,
            check=True,
        )
        return SimpleNamespace(
            stdout=json.dumps(json.loads(parsed.stdout) | {"text": json.dumps(answer)})
        )

    with (
        tempfile.TemporaryDirectory() as d,
        patch.object(controlled, "subprocess", SimpleNamespace(run=fake)),
    ):
        controlled.save(
            Path(d) / (frame["nonce"] + ".reserved"), {"frame": digest(frame)}
        )
        result = controlled.handle(
            {
                "candidate": c.model_dump(),
                "folder": d,
                "root": str(root),
                "frame": frame,
            }
        )
        require(
            result.get("answer") == expected and calls == [1],
            f"{name} fixture failed {result.get('failure')}",
        )
        u = Usage.model_validate(result["usage"])
        require(
            u.request == digest(frame)
            and u.response == digest(expected)
            and u.calls == 1,
            "receipt",
        )
    print(name, "read" if read else "decision", "passed", flush=True)


def main():
    root = Path(sys.argv[1]).resolve()
    controlled.inspect_bundle(root)
    if len(sys.argv) == 4:
        probe(root, sys.argv[2], sys.argv[3] == "read")
        return
    for c in controlled.lineup():
        for mode in ("read", "act"):
            subprocess.run(
                [sys.executable, "-B", "-m", __spec__.name, str(root), c.name, mode],
                timeout=80,
                check=True,
            )


if __name__ == "__main__":
    main()
