"""Optional adapter for the pinned six Mac clients. No model client or login at import or planning time.

This is the controlled, one exchange per call track only. Native agent loops require the isolated
supervisor protocol in campaign.Gateway. The bridge lives outside the owner application's imports.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from app.generation4.schema import digest

from .campaign import save
from .protocol import CONTRACT, ENTRANTS, Candidate, Decision, unpack
from .trial import require

PINS = "a8b673ee49c9d91b9e768ae1629e89e9e9ed0548ac09aa59cd5a9e3d3c00cc9a"
EXTERNAL = "56d321e758e9b145a4f7cfa082c70bbd3997bbce88ef64662a8dcf03cd07c873"
MODEL = "gpt-6.3-astra"
EFFORT = "medium"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inspect_bundle(root, external=True):
    root = root.resolve()
    for manifest, expected in (("pinned.json", PINS), ("external.json", EXTERNAL)):
        require(sha(root / manifest) == expected, "unapproved bundle manifest")
        if manifest == "external.json" and not external:
            continue
        for file, pin in json.loads((root / manifest).read_bytes()).items():
            p = root / file
            require(sha(p) == pin, "changed client dependency " + p.name)
    known = json.loads((root / "pinned.json").read_bytes())
    for d in (root, root / "runtime", root / "clients", root / "lab"):
        for p in d.glob("*"):
            if (
                p.suffix in {".py", ".so", ".pyc"}
                or p.is_dir()
                and (p / "__init__.py").exists()
            ):
                require(str(p.relative_to(root)) in known, "unregistered Python module")
    return digest([PINS, EXTERNAL])


def lineup(rates=(None, None)):
    from .lab import Treatment

    return [
        Candidate(
            name=n,
            treatment=Treatment(input_rate=rates[0], output_rate=rates[1]),
            build=digest([PINS, EXTERNAL]),
            adapter=sha(Path(__file__)),
            prompt=digest([CONTRACT, Decision.model_json_schema(), PINS]),
            model=MODEL,
            effort=EFFORT,
            track="controlled",
        )
        for n in ENTRANTS
    ]


class Controlled:
    def __init__(self, root, plan, folder):
        self.root = root.resolve()
        self.plan = plan
        self.folder = folder
        t = next(iter(plan["arms"].values()))["treatment"]
        self.lineup = lineup((t["input_rate"], t["output_rate"]))
        self.left = 0
        self.started = False

    def exchange(self, req, timeout):
        if req["op"] == "reserve":
            require(
                not self.started and req["plan"] == digest(self.plan), "grant reused"
            )
            require(
                self.plan["arms"]
                == {digest(c.model_dump()): c.model_dump() for c in self.lineup},
                "controlled lineup drift",
            )
            inspect_bundle(self.root)
            self.left = req["max_calls"]
            self.started = True
            # One shot, even if someone tries another output path for this approval.
            registry = self.folder.parent / (".approved-" + req["plan"])
            save(registry, {"plan": req["plan"], "limit": self.left})
            return {"approved": req["plan"], "max_calls": self.left, "isolated": True}
        require(
            self.started and self.left > 0 and req["plan"] == digest(self.plan),
            "allowance",
        )
        self.left -= 1
        payload = {
            "root": str(self.root),
            "folder": str(self.folder.resolve()),
            "candidate": req["candidate"],
            "frame": req["frame"],
        }
        process = subprocess.run(
            [sys.executable, "-B", "-m", "ops.gen4.controlled"],
            check=False,
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=Path(__file__).resolve().parents[2],
            env={
                "HOME": str(Path.home()),
                "PATH": os.environ["PATH"],
                "PYTHONNOUSERSITE": "1",
            },
        )
        if process.returncode:
            return {"failure": "adapter"}
        return json.loads(process.stdout)


def client(payload, meter):
    # Import only in the single-use bridge process after checking the full package.
    root = Path(payload["root"])
    inspect_bundle(root)
    sys.path.insert(0, str(root))
    import common

    common.GUIDE = CONTRACT
    import bridge
    import engines

    def validate(x, frame):
        if isinstance(x, dict) and set(x) == {"read"}:
            return x
        unpack(x)
        return x

    engines.validate = validate
    out, details = engines.decide(
        payload["candidate"]["name"], payload["frame"], meter, bridge.paths()
    )
    return out, details


def handle(payload):
    frame = payload["frame"]
    candidate = Candidate.model_validate(payload["candidate"])
    require(
        candidate
        in lineup((candidate.treatment.input_rate, candidate.treatment.output_rate)),
        "unknown controlled client",
    )
    nonce = frame["nonce"]
    directory = Path(payload["folder"])
    require(
        len(nonce) == 64
        and nonce.isalnum()
        and (directory / (nonce + ".reserved")).is_file(),
        "missing reservation",
    )
    reservation = json.loads((directory / (nonce + ".reserved")).read_bytes())
    require(reservation["frame"] == digest(frame), "wrong frame")
    root = Path(payload["root"])
    start = time.monotonic()

    class Meter:
        live = True  # Select the pinned gateway controller. Dispatch still requires a reserved slot.
        usage = None

        def request(self, messages):
            import common
            import driver

            encoded = common.pack(messages)
            require(
                common.pack(frame) in messages[-1]["content"] and len(encoded) < 200000,
                "invalid model frame",
            )
            slot = directory / (nonce + ".slot")
            save(
                slot,
                {"request": hashlib.sha256(encoded.encode()).hexdigest(), "live": True},
            )
            r = subprocess.run(
                [shutil.which("node"), root / "gateway.mjs", "--reserved"],
                input=encoded,
                check=True,
                capture_output=True,
                text=True,
                timeout=min(120, frame["remaining"]["ms"] / 1000),
                env={
                    "HOME": str(Path.home()),
                    "PATH": os.defpath,
                    "TRIAL_SLOT": str(slot),
                },
            )
            reply = common.parse(r.stdout)
            self.receipt = digest(reply.pop("id"))
            save(
                directory / (nonce + ".provider"),
                {"provider": reply, "receipt": self.receipt},
            )
            self.usage = driver.receipt(dict(reply, id=self.receipt), 10**8)
            return common.parse(reply["text"])

    meter = Meter()
    try:
        answer, detail = client(payload, meter)
    except Exception:  # noqa: BLE001 — preserve failed metered client attempts
        if meter.usage is None:
            return {
                "failure": "adapter"
                if not (directory / (nonce + ".slot.used")).exists()
                else "provider"
            }
        # Known metered but unusable response. Preserve evidence and trigger a protocol hold.
        answer = None
        detail = {"invalid": True}
    return {
        "answer": answer,
        "details": detail,
        "usage": {
            "receipt": meter.receipt,
            "request": digest(frame),
            "response": digest(answer),
            "configuration": digest(candidate.model_dump()),
            "calls": 1,
            "input_tokens": meter.usage["prompt_tokens"],
            "output_tokens": meter.usage["completion_tokens"],
            "micros": 0,
            "ms": round((time.monotonic() - start) * 1000),
        },
    }


if __name__ == "__main__":
    # The wire is private to Controlled. Never accept an unreserved frame.
    print(json.dumps(handle(json.load(sys.stdin))))
