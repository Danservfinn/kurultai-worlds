"""Offline controlled-client contract probes. No provider, credentials or campaign."""

import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from app.generation4.schema import digest
from app.generation5.schema import Recipe
from ops.gen4.controlled import inspect_bundle, lineup
from ops.gen4.trial import require

from .lab import GUIDE, Budget, Reply, Session, fingerprint

CONTRACT = (
    GUIDE
    + """
Return exactly {"act": Reply} using the supplied JSON schema. Copy id into Reply.frame.
No reads or tool calls. The horizon is 60 months. This is a simulation only."""
)


def validate(out, frame):
    require(type(out) is dict and set(out) == {"act"}, "one decision required")
    reply = Reply.model_validate(out["act"])
    require(reply.frame == frame["id"], "stale decision")
    firms = set(frame["payload"]["observed"]["companies"])
    d = reply.decision
    require(
        (
            set(d.policies)
            | set(d.requests)
            | set(d.withdraw)
            | {f.company for f in reply.forecasts}
        )
        <= firms,
        "scope",
    )
    return out


def adapter(root, name, frame, meter):
    """Run inside a single-use process. The caller supplies transport."""
    inspect_bundle(root)
    sys.path.insert(0, str(root))
    import common

    common.GUIDE = CONTRACT
    import engines

    engines.validate = validate
    engines.PLAN = '\nReturn {"plans":[{"net_cents":integer,"act":Reply}]} with 1 to 6 distinct options valued through month 60.'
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
    session = Session(Recipe(portfolio="all", conditions="executive"), arm, Budget())
    frame = session.frame()
    expected = {
        "frame": frame["id"],
        "decision": {
            "policies": {
                k: {
                    "forecast_profit": 0,
                    "probability_positive": 0.5,
                    "initiatives": ["Security", "IT"],
                }
                for k in session.world.firms
            }
        },
    }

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
                            "act": {"frame": frame["id"], "decision": {}},
                            "net_cents": -1,
                        },
                        {"act": expected, "net_cents": 1},
                    ]
                }
            return answer

    meter = Fixture()
    answer, _ = adapter(root, name, frame, meter)
    require(answer == {"act": expected} and meter.count == 1, "adapter mismatch")
    session.accept(
        answer["act"],
        {
            "receipt": digest([arm, frame["id"], answer]),
            "calls": 1,
            "tokens": 15,
            "ms": 1,
            "cost_cents": 0,
        },
    )
    require(session.world.m == 1, "settlement failed")
    print(name, arm, "fixture passed", flush=True)


def main():
    root = Path(sys.argv[1]).resolve()
    if len(sys.argv) == 3:
        probe(root, sys.argv[2])
        return
    for c in lineup():
        with TemporaryDirectory() as tmp:
            subprocess.run(
                [sys.executable, "-B", "-m", "ops.gen5.preflight", str(root), c.name],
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
