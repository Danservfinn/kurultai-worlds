"""Analysis and unapproved study manifests. No provider dispatch."""

import math
import statistics as st
from pathlib import Path
from random import Random

from app.generation4.schema import digest
from app.generation6.core import need
from app.generation6.world import VERSION, Recipe


def fingerprint():
    root = Path(__file__).resolve().parents[2]
    return digest(
        {
            str(p.relative_to(root)): p.read_text()
            for p in sorted(
                [
                    *root.glob("app/generation6/*.py"),
                    *root.glob("ops/gen6/*.py"),
                    root / "app/generation5/executives.py",
                    root / "ops/g6_portfolio.py",
                    root / "ops/gen4/controlled.py",
                    root / "app/generation5/calibration.py",
                    root / "app/generation5/schema.py",
                    root / "uv.lock",
                    root / "app/generation4/engine.py",
                    root / "app/generation4/schema.py",
                    root / "ops/gen4/sandbox.py",
                    *root.glob("fixtures/gen6/*"),
                ]
            )
            if p.is_file()
        }
    )


def prepare(r: Recipe, cap=0):
    need(
        r.months == 12
        and r.company == "hvac"
        and type(cap) is int
        and cap >= 0
        and r.seed <= 2**31 - 10,
        "pilot",
    )
    cells = []
    for seed in range(r.seed, r.seed + 10):
        for price in ("A", "B"):
            for noise in ("low", "high"):
                for arm, repeat in [("rules", 1), ("minimal", 1)] + (
                    [("minimal", 2)] if price == "A" and noise == "low" else []
                ):
                    cells.append(
                        {
                            "seed": seed,
                            "arm": arm,
                            "repeat": repeat,
                            "price": price,
                            "noise": noise,
                        }
                    )
    plan = {
        "engine": VERSION,
        "code": fingerprint(),
        "recipe": r.model_dump(),
        "cells": cells,
        "max_calls": 50 * cap,
        "dispatch": False,
        "approval": None,
        "release": False,
        "requires": [
            "independent supervisor",
            "separate grant",
            "freeze real rate sheet and images",
            "independent holdout",
        ],
    }
    return {"plan": plan, "seal": digest(plan)}


def paired(rows, margin):
    need(margin > 0 and len(rows) >= 10, "pilot required")
    grouped = {}
    for x in rows:
        need(x["complete"] and x["verified"] and not x["veto"], "ineligible")
        slot = grouped.setdefault(x["seed"], {})
        key = (x["arm"], x["repeat"])
        need(key not in slot, "duplicate")
        slot[key] = x["profit"]
    need(len(grouped) >= 10, "independent worlds")
    keys = set(next(iter(grouped.values())))
    need(all(set(v) == keys for v in grouped.values()), "missing cells")

    def avg(v, arm):
        return st.mean(y for (k, i), y in v.items() if k == arm)

    delta = [avg(v, "minimal") - avg(v, "rules") for v in grouped.values()]
    rng = Random(27)
    n = len(delta)
    bs = sorted(st.mean(rng.choices(delta, k=n)) for _ in range(2000))
    return {
        "n": n,
        "mean": st.mean(delta),
        "median": st.median(delta),
        "interval": [bs[49], bs[1949]],
        "downside": st.mean(sorted(delta)[: math.ceil(0.1 * n)]),
        "required": max(10, math.ceil((2.802 * st.stdev(delta) / margin) ** 2)),
        "ranking": False,
    }
