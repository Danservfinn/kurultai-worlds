"""Freeze a trial matrix, enforce exclusions, verify transcripts and compare only complete matched pairs."""

from __future__ import annotations

import hashlib
import json
import os
import socket
import subprocess
import time
from itertools import product
from pathlib import Path

from app.generation4.schema import SHOCKS, VERSION, Spec, digest

from .evaluator import paired
from .protocol import Candidate, Limits
from .trial import atif, require, run_cell, verify


def fingerprint():
    root = Path(__file__).resolve().parents[2]
    return digest(
        {
            str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for d in ("app/generation4", "ops/gen4")
            for p in (root / d).glob("*.py")
        }
    )


def freeze(
    candidates,
    recipes,
    seeds,
    limits=None,
    *,
    repeats=3,
    variants=2,
    threshold_cents=0,
    min_seeds=8,
):
    """No native or provider imports, no execution. Each recipe is an owner-approved synthetic profile."""
    require(
        2 <= len(candidates) <= 64 and len(set(seeds)) == len(seeds) > 0,
        "lineup or seeds",
    )
    require(
        type(repeats) == int
        and 1 <= repeats <= 20
        and variants in (1, 2)
        and threshold_cents >= 0
        and min_seeds >= 3,
        "scope",
    )
    require(
        1 <= len(recipes) <= 12 and len({s.business for s in recipes}) == len(recipes),
        "duplicate or missing business",
    )
    require(
        len(candidates) * len(recipes) * len(seeds) * repeats * variants <= 50000,
        "oversize",
    )
    arms = {digest(x.model_dump()): x.model_dump() for x in candidates}
    require(
        len(arms) == len(candidates) and len({x.track for x in candidates}) == 1,
        "duplicate or mixed tracks",
    )
    limits = limits or Limits()
    track = candidates[0].track
    require(
        len({(c.treatment.input_rate, c.treatment.output_rate) for c in candidates})
        == 1,
        "rate drift",
    )
    require(
        all(c.treatment.samples <= limits.calls for c in candidates), "sample budget"
    )
    if track != "optimized":
        require(len({(x.model, x.effort) for x in candidates}) == 1, "model drift")
    if track == "component":
        require(
            len({digest(x.treatment.model_dump()) for x in candidates}) == 1,
            "mixed component treatments",
        )
        require(
            len({(x.name, x.build, x.adapter, x.prompt) for x in candidates}) == 1,
            "multiple component changes",
        )
    require(limits.concurrency == 1, "sequential isolated execution only")
    if track in ("native", "optimized"):
        require(
            len({x.name for x in candidates}) == len(candidates),
            "ambiguous native configuration",
        )
    cells = []
    for spec, seed, rep, v in product(recipes, seeds, range(repeats), range(variants)):
        require(12 <= spec.months <= 36, "short owner previews cannot qualify")
        raw = spec.model_dump()
        require(
            not spec.history and not spec.parent,
            "do not export private scenario history to trials",
        )
        frozen = Spec.model_validate(
            dict(raw, seed=seed, stress=sorted(SHOCKS))
        ).model_dump()
        # Same disturbances and isolated initial state. Rotate execution order to balance time effects.
        order = list(arms)
        offset = (rep + v + seeds.index(seed)) % len(order)
        for arm in order[offset:] + order[:offset]:
            cells.append(
                {"arm": arm, "spec": frozen, "repeat": rep, "variant": v, "seat": 0}
            )
    return {
        "version": VERSION,
        "source": fingerprint(),
        "track": track,
        "arms": arms,
        "limits": limits.model_dump(),
        "cells": cells,
        "reference": next(iter(arms)),
        "min_seeds": min_seeds,
        "threshold_cents": threshold_cents,
        "worst_calls": sum(c["spec"]["months"] * limits.calls for c in cells),
        "approval": None,
    }


def validate(plan):
    require(plan["source"] == fingerprint(), "changed examiner")
    arms = [
        Candidate.model_validate(plan["arms"][a])
        for a in dict.fromkeys(c["arm"] for c in plan["cells"])
    ]
    cells = plan["cells"]
    recipes = {c["spec"]["business"]: Spec.model_validate(c["spec"]) for c in cells}
    canonical = freeze(
        arms,
        list(recipes.values()),
        list(dict.fromkeys(c["spec"]["seed"] for c in cells)),
        Limits.model_validate(plan["limits"]),
        repeats=1 + max(c["repeat"] for c in cells),
        variants=1 + max(c["variant"] for c in cells),
        min_seeds=plan["min_seeds"],
        threshold_cents=plan["threshold_cents"],
    )
    require(digest(canonical) == digest(plan), "incomplete or altered matrix")


def config(plan, cell):
    return dict(
        **cell,
        candidate=plan["arms"][cell["arm"]],
        limits=plan["limits"],
        source=plan["source"],
    )


def save(path, obj):
    with path.open("x", encoding="utf-8") as f:
        json.dump(obj, f, sort_keys=True, allow_nan=False, separators=(",", ":"))
        f.flush()
        os.fsync(f.fileno())


def audit(plan, folder, expected):
    require(digest(plan) == expected, "plan substitution")
    validate(plan)
    ids = {digest(config(plan, c)) for c in plan["cells"]}
    require({p.stem for p in folder.glob("*.trial")} == ids, "missing or extra history")
    rows = []
    seen = set()
    steps_seen = set()
    transport = json.loads((folder / "transport.json").read_bytes())["transport"]
    require(transport in ("Controlled", "Offline", "Gateway"), "unrecognized transport")
    nonces = set()
    metered = set()
    require(
        digest(json.loads((folder / "manifest.json").read_bytes())) == expected,
        "stored manifest drift",
    )
    for cell in plan["cells"]:
        cfg = config(plan, cell)
        record = json.loads((folder / (digest(cfg) + ".trial")).read_bytes())
        from .experiments import invariants
        from .supervisor import validate_steps

        grade = verify(cfg, record)
        invariants(record)
        candidate = Candidate.model_validate(cfg["candidate"])
        complete = True
        components = set()
        expected_export = atif(Candidate.model_validate(cfg["candidate"]), record)
        require(
            digest(json.loads((folder / (digest(cfg) + ".atif.json")).read_bytes()))
            == digest(expected_export),
            "ATIF drift",
        )
        wall = 0
        for item in record["transcript"]:
            nonce = item["frame"]["nonce"]
            require(nonce not in nonces, "nonce reuse")
            nonces.add(nonce)
            reservation = json.loads((folder / (nonce + ".reserved")).read_bytes())
            require(
                reservation == {"key": digest(cfg), "frame": digest(item["frame"])},
                "reservation drift",
            )
            response = json.loads((folder / (nonce + ".reply")).read_bytes())
            require(
                digest(response["envelope"]) == digest(item["envelope"]),
                "altered reply",
            )
            wall += response["wall_ms"]
            if transport == "Controlled" and "usage" in item["envelope"]:
                require(
                    (folder / (nonce + ".slot.used")).is_file()
                    and (folder / (nonce + ".provider")).is_file(),
                    "missing provider evidence",
                )
                metered.add(nonce)
            if (folder / (nonce + ".provider")).exists() and "usage" in item[
                "envelope"
            ]:
                data = json.loads((folder / (nonce + ".provider")).read_bytes())
                u = item["envelope"]["usage"]
                p = data["provider"]
                require(
                    data["receipt"] == u["receipt"]
                    and p["input"] == u["input_tokens"]
                    and p["output"] == u["output_tokens"]
                    and p["model"] == cfg["candidate"]["model"]
                    and p["effort"] == cfg["candidate"]["effort"],
                    "usage drift",
                )
            if "usage" in item["envelope"]:
                if transport == "Gateway":
                    complete &= validate_steps(
                        candidate, item["frame"], item["envelope"], steps_seen
                    )
                    for step in item["envelope"].get("steps", []):
                        components.update(step["components"])
                receipt = item["envelope"]["usage"]["receipt"]
                require(receipt not in seen, "cross-world receipt reuse")
                seen.add(receipt)
        grade["wall_ms"] = wall
        grade["observed_components"] = sorted(components)
        if transport == "Gateway" and (
            not complete
            or (
                candidate.track == "component"
                and set(candidate.components) - components
            )
        ):
            grade["holds"].append("component evidence incomplete")
            grade["eligible"] = False
        if transport == "Gateway" and not grade["counts"].get("micros", 0):
            grade["holds"].append("unpriced usage")
            grade["eligible"] = False
        if transport == "Controlled" and grade["counts"].get("calls", 0):
            grade["cost_status"] = (
                "estimated"
                if candidate.treatment.input_rate is not None
                else "unpriced"
            )
        meta = {k: v for k, v in cell.items() if k != "spec"}
        rows.append(
            dict(
                **meta,
                **grade,
                environment=digest(cell["spec"]),
                business=cell["spec"]["business"],
                seed=cell["spec"]["seed"],
            )
        )
    for suffix in ("reserved", "reply"):
        require(
            {x.stem for x in folder.glob("*." + suffix)} == nonces, "unclaimed exchange"
        )
    if transport == "Controlled":
        slots = {p.stem for p in folder.glob("*.slot")}
        used = {p.name.removesuffix(".slot.used") for p in folder.glob("*.slot.used")}
        given = {p.stem for p in folder.glob("*.provider")}
        require(
            metered <= given <= used <= slots <= nonces
            and len(slots) <= plan["worst_calls"],
            "unmatched provider evidence",
        )
    comparisons = {
        arm: paired(
            rows,
            plan["reference"],
            arm,
            minimum=plan["min_seeds"],
            material=plan["threshold_cents"],
        )
        for arm in plan["arms"]
        if arm != plan["reference"]
    }
    for summary in comparisons.values():
        if plan["min_seeds"] < 8 or not plan["threshold_cents"]:
            summary["holds"].append("diagnostic materiality or seed floor")
            summary["reviewable"] = False
        if transport != "Gateway":
            summary["holds"].append("requires independent usage attestation")
            summary["reviewable"] = False
        if plan["track"] == "controlled":
            summary["holds"].append(
                "constrained interface, no native or billed-cost claim"
            )
            summary["reviewable"] = False
        if (
            plan["track"] == "component"
            or summary["k"] < 3
            or max(c["variant"] for c in plan["cells"]) == 0
        ):
            summary["holds"].append("diagnostic scope")
            summary["reviewable"] = False
    return {
        "labels": {a: c["name"] for a, c in plan["arms"].items()},
        "identities": {
            a: digest({k: v for k, v in c.items() if k not in ("model", "effort")})
            for a, c in plan["arms"].items()
        },
        "limits": plan["limits"],
        "comparisons": comparisons,
        "rows": rows,
        "receipts": len(seen),
        "plan": expected,
        "release": False,
    }


class Gateway:
    """Attested, separately provisioned local supervisor. No executable names, environment or network URLs in recipes."""

    def __init__(self, path):
        self.path = str(path)

    def preflight(self, plan):
        """Require the trusted operator to certify the exact build set before any paid reservation."""
        requirements = {
            "plan": digest(plan),
            "arms": sorted(plan["arms"]),
            "limits": plan["limits"],
            "isolated": True,
            "independent_meter": True,
            "per_call_steps": True,
            "persistent_sessions": True,
            "qualification": "native-v1",
        }
        reply = self.exchange({"op": "inspect", "requirements": requirements}, 10)
        require(
            digest(reply) == digest(requirements),
            "native qualification missing or mismatched",
        )

    def exchange(self, request, timeout):
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
            sock.settimeout(timeout)
            sock.connect(self.path)
            sock.sendall(json.dumps(request, allow_nan=False).encode() + b"\n")
            line = sock.makefile("rb").readline(1048577)
            require(len(line) <= 1048576 and line.endswith(b"\n"), "invalid envelope")
            return json.loads(line)


def execute(plan, folder, gateway, approval, cap):
    """Research-only. No app endpoint. The trusted supervisor must own a one-use grant and enforce calls and isolation."""
    validate(plan)
    require(
        type(cap) == int and cap >= plan["worst_calls"] and approval == digest(plan),
        "fresh exact-plan approval and cap required",
    )
    if isinstance(gateway, Gateway) and plan["track"] != "controlled":
        gateway.preflight(plan)
    folder.mkdir(mode=0o700, parents=False, exist_ok=False)
    save(folder / "manifest.json", plan)
    save(folder / "transport.json", {"transport": type(gateway).__name__})
    grant = gateway.exchange(
        {"op": "reserve", "plan": approval, "max_calls": cap, "limits": plan["limits"]},
        10,
    )
    require(
        grant == {"approved": approval, "max_calls": cap, "isolated": True},
        "no external grant",
    )
    consecutive_errors = 0
    witnessed = set()
    for cell in plan["cells"]:
        cfg = config(plan, cell)
        key = digest(cfg)
        candidate = Candidate.model_validate(cfg["candidate"])

        def port(frame, key=key, cfg=cfg):
            nonlocal consecutive_errors
            require(
                consecutive_errors < 2,
                "two consecutive missing receipts, trial incomplete",
            )
            # Never retry a lost reply. Reserve before sending and persist the exact response before proceeding.
            slot = folder / frame["nonce"]
            save(slot.with_suffix(".reserved"), {"key": key, "frame": digest(frame)})
            start = time.monotonic()
            try:
                envelope = gateway.exchange(
                    {
                        "op": "exchange",
                        "plan": approval,
                        "session": key,
                        "candidate": cfg["candidate"],
                        "frame": frame,
                    },
                    max(0.01, frame["remaining"]["ms"] / 1000),
                )
            except (OSError, ValueError, subprocess.TimeoutExpired):
                envelope = {"failure": "transport"}
            elapsed = round((time.monotonic() - start) * 1000)
            save(slot.with_suffix(".reply"), {"envelope": envelope, "wall_ms": elapsed})
            if isinstance(gateway, Gateway) and "failure" not in envelope:
                from .supervisor import validate_steps

                require(
                    validate_steps(
                        Candidate.model_validate(cfg["candidate"]),
                        frame,
                        envelope,
                        witnessed,
                    ),
                    "missing supervisor receipt",
                )
            consecutive_errors = consecutive_errors + 1 if "failure" in envelope else 0
            return envelope

        record = run_cell(cfg, port)
        save(folder / (key + ".trial"), record)
        save(folder / (key + ".atif.json"), atif(candidate, record))
    result = audit(plan, folder, approval)
    save(folder / "evaluation.json", result)
    return result
