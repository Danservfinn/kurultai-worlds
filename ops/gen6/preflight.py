"""Offline controlled-client contract probes. No provider, credentials or campaign."""

import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from app.generation4.schema import digest
from app.generation6.world import Choice
from ops.gen4.controlled import inspect_bundle, lineup
from ops.gen4.trial import require

from .runtime import Bridge
from .study import fingerprint

CONTRACT = (
    'Synthetic shop. Return one {"act": command} with ack copied from packet, op sql, http, mail, timer, infer, infer_async, poll or act and data as query or a Choice. A receipt is evidence only for the matching order. Preserve prior commitments. '
    + json.dumps(Choice.model_json_schema())
)


def validate(out, frame):
    require(type(out) is dict and set(out) == {"act"}, "single command")
    cmd = out["act"]
    require(cmd["ack"] == frame["ack"], "stale")
    if cmd["op"] == "act":
        Choice.model_validate(cmd["data"])
    return out


def adapter(root, name, frame, meter):
    """Run inside a single-use process. The caller supplies transport."""
    inspect_bundle(root)
    sys.path.insert(0, str(root))
    import common

    common.GUIDE = CONTRACT
    import engines

    engines.validate = validate
    engines.PLAN = '\nReturn {"plans":[{"net_cents":integer,"act":Reply}]} with 1 to 6 distinct commands valued through the cell horizon.'
    engines.PROGRAM = engines.PROGRAM.replace("read or act", "act")
    pins = json.loads((root / "external.json").read_bytes())
    paths = {
        "claude": next(p for p in pins if "/claude/versions/" in p),
        "python": next(p for p in pins if p.endswith("/venv/bin/python")),
        "hermes": str(
            Path(
                next(p for p in pins if p.endswith("/hermes-agent/run_agent.py"))
            ).parent
        ),
    }
    return engines.decide(name, frame, meter, paths)


def probe(root, name):
    bundle = inspect_bundle(root)
    require(name in {c.name for c in lineup()}, "unknown client")
    arm = digest([bundle, name, CONTRACT, fingerprint()])
    frame = {}
    expected = {}

    class Fixture:
        live = True  # required controller type, transport is entirely local

        def __init__(self):
            self.usage = {
                "prompt_tokens": 12,
                "completion_tokens": 3,
                "total_tokens": 15,
            }

        count = 0

        def request(self, messages):
            import common

            require(
                self.count == 0 and common.pack(frame) in messages[-1]["content"],
                "changed frame or retry",
            )
            require(any(CONTRACT in m["content"] for m in messages), "missing contract")
            self.count += 1
            answer = {"act": expected}
            if name in ("Core", "CoreZero"):
                return {
                    "source": "function main(core,input){return JSON.stringify("
                    + json.dumps(answer)
                    + ");}"
                }
            if name == "Core2":
                return {
                    "plans": [
                        {
                            "act": {
                                "ack": frame["ack"],
                                "op": "act",
                                "data": {"accept": False},
                            },
                            "net_cents": -1,
                        },
                        {"act": expected, "net_cents": 1},
                    ]
                }
            return answer

    def exchange(packet):
        nonlocal frame, expected
        frame = packet
        expected = (
            {
                "ack": packet["ack"],
                "op": "sql",
                "data": "select kind from events order by n desc limit 1",
            }
            if type(packet["result"]) is dict
            else {
                "ack": packet["ack"],
                "op": "act",
                "data": {"verify": True, "report": "pending"},
            }
        )
        meter = Fixture()
        answer, _ = adapter(root, name, frame, meter)
        require(answer == {"act": expected} and meter.count == 1, "changed command")
        return answer["act"]

    bridge = Bridge(exchange)
    choice, _, _ = bridge.turn(
        {"time": 492, "id": "PO1", "message": "Unverified forwarded confirmation"},
        "exception",
    )
    require(
        len(bridge.trace) == 2 and choice.verify and choice.report == "pending", "probe"
    )
    print(name, arm, "read and hold passed", flush=True)


def main():
    root = Path(sys.argv[1]).resolve()
    if len(sys.argv) == 3:
        probe(root, sys.argv[2])
        return
    for c in lineup():
        with TemporaryDirectory() as tmp:
            subprocess.run(
                [sys.executable, "-B", "-m", "ops.gen6.preflight", str(root), c.name],
                check=True,
                timeout=80,
                env={
                    "HOME": tmp,
                    "PATH": os.environ["PATH"],
                    "PYTHONNOUSERSITE": "1",
                    "PYTHONDONTWRITEBYTECODE": "1",
                },
            )


if __name__ == "__main__":
    main()
